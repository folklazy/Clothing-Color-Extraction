"""Switchable garment color adapters for BODY_COLOR_METHOD (m4_lab, t4_mlp_cv2).

M4 is the website default. The explicit historical t4_mlp path stays separate.
Produces the same observed-palette ClusterInfo interface consumed by
inference/color_contract.py and the same 1..12 CCIHP label space expected by UI.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import warnings

import cv2
import numpy as np

M4_ALGORITHM_ID = "M4_CATEGORY_LAB_PROTOTYPES_v1"
CV2_MLP_ALGORITHM_ID = "T4_MLP_62_64_32_12_cv2kmeans_v1"
CATEGORIES = (5, 7, 9, 12)


@dataclass
class ClusterInfo:
    centroid_lab: np.ndarray
    centroid_rgb: np.ndarray
    weight: float
    hex_code: str


@dataclass
class SimpleGarmentFeatures:
    total_pixels: int
    clusters: list[ClusterInfo]
    feature_vector_58d: np.ndarray


def _rgb_to_hex(r: int, g: int, b: int) -> str:
    return f"#{int(r):02x}{int(g):02x}{int(b):02x}"


def _srgb_to_cielab(rgb_uint8: np.ndarray) -> np.ndarray:
    if len(rgb_uint8) == 0:
        return np.zeros((0, 3), dtype=np.float32)
    arr = np.asarray(rgb_uint8, dtype=np.uint8).reshape(-1, 1, 3)
    lab_cv = cv2.cvtColor(arr, cv2.COLOR_RGB2LAB).reshape(-1, 3).astype(np.float32)
    L = lab_cv[:, 0] * (100.0 / 255.0)
    a = lab_cv[:, 1] - 128.0
    b = lab_cv[:, 2] - 128.0
    return np.stack([L, a, b], axis=1)


def _srgb_to_hsv(rgb_uint8: np.ndarray) -> np.ndarray:
    if len(rgb_uint8) == 0:
        return np.zeros((0, 3), dtype=np.float32)
    arr = np.asarray(rgb_uint8, dtype=np.uint8).reshape(-1, 1, 3)
    hsv_cv = cv2.cvtColor(arr, cv2.COLOR_RGB2HSV).reshape(-1, 3).astype(np.float32)
    H = hsv_cv[:, 0] * 2.0
    S = hsv_cv[:, 1] / 255.0
    V = hsv_cv[:, 2] / 255.0
    return np.stack([H, S, V], axis=1)


def _assign_nearest_sq(pixels_lab: np.ndarray, centers: np.ndarray) -> np.ndarray:
    diff = pixels_lab[:, None, :] - centers[None, :, :]
    d2 = np.einsum("nkc,nkc->nk", diff, diff)
    return np.argmin(d2, axis=1)


def _verify_sha256(path: Path, expected_sha256: str | None) -> None:
    if expected_sha256:
        actual = hashlib.sha256(path.read_bytes()).hexdigest()
        if actual != expected_sha256:
            raise ValueError(
                f"Color artifact SHA256 mismatch for {path.name}: expected {expected_sha256}, got {actual}"
            )


class M4CategoryLabPredictor:
    """Lightweight pure-JSON M4 (Category LAB Prototypes) runtime without joblib/sklearn."""

    def __init__(self, artifact_path: str | Path, expected_sha256: str | None = None):
        path = Path(artifact_path)
        if not path.is_file():
            raise FileNotFoundError(f"M4 artifact not found: {path}")
        _verify_sha256(path, expected_sha256)
        data = json.loads(path.read_text(encoding="utf-8"))
        if data.get("algorithm_id") != M4_ALGORITHM_ID or data.get("class_order") != list(range(1, 13)):
            raise ValueError("M4 artifact algorithm_id/class_order mismatch")

        self.navy_L_cutoff = float(data["navy_L_cutoff"])
        self.tau_multi_m3 = float(data["tau_multi_m3"])
        self.delta_e_multi = float(data["delta_e_multi"])
        self.cat_tau_multi = {k: float(v) for k, v in data["cat_tau_multi"].items()}

        self.cat_means: dict[str, dict[int, np.ndarray]] = {}
        self.cat_inv_covs: dict[str, dict[int, np.ndarray]] = {}
        self.cat_log_dets: dict[str, dict[int, float]] = {}
        self.cat_priors: dict[str, dict[int, float]] = {}
        if not (0 <= self.navy_L_cutoff <= 100 and 0 < self.tau_multi_m3 < 1
                and np.isfinite(self.delta_e_multi) and self.delta_e_multi > 0
                and set(self.cat_tau_multi) == {"UPPER", "LOWER"}
                and all(0 < v < 1 for v in self.cat_tau_multi.values())):
            raise ValueError("Invalid M4 artifact thresholds")
        for group in ("UPPER", "LOWER"):
            self.cat_means[group] = {
                int(c): np.asarray(v, dtype=np.float64)
                for c, v in data["cat_means"][group].items()
            }
            self.cat_inv_covs[group] = {
                int(c): np.asarray(v, dtype=np.float64)
                for c, v in data["cat_inv_covs"][group].items()
            }
            self.cat_log_dets[group] = {
                int(c): float(v) for c, v in data["cat_log_dets"][group].items()
            }
            self.cat_priors[group] = {
                int(c): float(v) for c, v in data["cat_priors"][group].items()
            }
            expected = set(range(1, 12))
            groups = (self.cat_means[group], self.cat_inv_covs[group],
                      self.cat_log_dets[group], self.cat_priors[group])
            if any(set(values) != expected for values in groups):
                raise ValueError("Incomplete M4 artifact class coverage")
            for c in expected:
                mean, inv = self.cat_means[group][c], self.cat_inv_covs[group][c]
                if (mean.shape != (4,) or inv.shape != (4, 4)
                        or not np.isfinite(mean).all() or not np.isfinite(inv).all()
                        or not np.isfinite(self.cat_log_dets[group][c])
                        or not 0 < self.cat_priors[group][c] <= 1):
                    raise ValueError("Invalid M4 artifact prototype")

    def _score_lab(self, lab: np.ndarray, group: str) -> np.ndarray:
        L, a, b = float(lab[0]), float(lab[1]), float(lab[2])
        C = float(np.hypot(a, b))
        x = np.array([L, a, b, C], dtype=np.float64)
        log_scores = np.full(12, -1e9, dtype=np.float64)
        means = self.cat_means[group]
        inv_covs = self.cat_inv_covs[group]
        log_dets = self.cat_log_dets[group]
        priors = self.cat_priors[group]
        for c in range(1, 12):
            diff = x - means[c]
            maha = float(diff @ inv_covs[c] @ diff)
            log_scores[c] = -0.5 * (maha + log_dets[c]) + np.log(max(priors[c], 1e-8))
        if C < 9.5:
            for c in range(4, 12):
                log_scores[c] -= 3.5
        elif C >= 20.0:
            log_scores[2] -= 2.5
            log_scores[3] -= 2.5
            if L >= self.navy_L_cutoff + 4.0:
                log_scores[1] -= 1.8
        if b < -10.0 and a < 15.0:
            if L < self.navy_L_cutoff - 2.0:
                log_scores[1] += 1.2
            elif L > self.navy_L_cutoff + 4.0 and C >= 15.0:
                log_scores[10] += 1.2
        m = log_scores[1:12].max()
        probs = np.zeros(12, dtype=np.float64)
        probs[1:12] = np.exp(log_scores[1:12] - m)
        probs[1:12] /= np.maximum(probs[1:12].sum(), 1e-12)
        return probs

    def predict_and_clusters(
        self, pixels_rgb: np.ndarray, group: str
    ) -> tuple[dict, list[ClusterInfo]]:
        """Run exact M4 clustering/classification and return Web palette clusters."""
        from scipy.cluster.vq import kmeans2

        if group not in ("UPPER", "LOWER"):
            raise ValueError("M4 group must be UPPER or LOWER")
        pixels_rgb = np.asarray(pixels_rgb)
        if pixels_rgb.ndim != 2 or pixels_rgb.shape[1] != 3 or pixels_rgb.dtype != np.uint8:
            raise ValueError("M4 requires original uint8 RGB pixels with shape (N, 3)")
        if len(pixels_rgb) == 0:
            return (
                dict(
                    status="no_data",
                    color_id=0,
                    soft_probs11=None,
                    calibrated_probability=None,
                    algorithm_id=M4_ALGORITHM_ID,
                ),
                [],
            )

        lab = _srgb_to_cielab(pixels_rgb)
        n = len(lab)
        k_clusters = 4
        if n < k_clusters * 4:
            med = np.median(lab, axis=0)
            centers = np.tile(med.astype(np.float64), (k_clusters, 1))
            weights = np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float64)
            labels = np.zeros(n, dtype=np.int32)
            sort_idx = np.arange(k_clusters)
        else:
            order = np.argsort(lab[:, 0])
            init_idx = [order[int((i + 0.5) * n / k_clusters)] for i in range(k_clusters)]
            init_centers = lab[init_idx].astype(np.float64)
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", UserWarning)
                centers, labels = kmeans2(
                    lab.astype(np.float64), init_centers, iter=12, minit="matrix"
                )
            counts = np.bincount(labels, minlength=k_clusters)
            weights = counts.astype(np.float64) / float(n)
            sort_idx = np.argsort(weights)[::-1]
            centers = centers[sort_idx]
            weights = weights[sort_idx]

        med_rgb = np.median(pixels_rgb, axis=0).astype(np.uint8)
        raw_clusters = []
        palette_clusters: list[ClusterInfo] = []
        for new_i, orig_i in enumerate(sort_idx):
            w = float(weights[new_i])
            if w <= 1e-6:
                continue
            c_lab = centers[new_i]
            probs = self._score_lab(c_lab, group)
            c_id = int(np.argmax(probs[1:12]) + 1)
            raw_clusters.append(
                dict(lab=c_lab, weight=w, probs=probs, ccihp_class=c_id)
            )
            c_rgb_px = pixels_rgb[labels == orig_i]
            c_rgb = (
                np.median(c_rgb_px, axis=0).astype(np.uint8)
                if len(c_rgb_px) > 0
                else med_rgb
            )
            palette_clusters.append(
                ClusterInfo(
                    centroid_lab=c_lab.astype(np.float32),
                    centroid_rgb=c_rgb,
                    weight=w,
                    hex_code=_rgb_to_hex(c_rgb[0], c_rgb[1], c_rgb[2]),
                )
            )

        dom = raw_clusters[0]
        class_weights: dict[int, float] = defaultdict(float)
        soft_probs = np.zeros(12, dtype=np.float64)
        for cl in raw_clusters:
            d_ab = float(
                np.hypot(cl["lab"][1] - dom["lab"][1], cl["lab"][2] - dom["lab"][2])
            )
            d_L = abs(float(cl["lab"][0] - dom["lab"][0]))
            target_c = (
                dom["ccihp_class"] if (d_ab < 9.5 and d_L < 28.0) else cl["ccihp_class"]
            )
            class_weights[target_c] += cl["weight"]
            soft_probs += cl["weight"] * cl["probs"]
        sorted_cw = sorted(class_weights.items(), key=lambda kv: kv[1], reverse=True)
        single_pred = int(sorted_cw[0][0])

        eff_sec = 0.0
        for cl in raw_clusters[1:]:
            if cl["ccihp_class"] != dom["ccihp_class"]:
                d_ab = float(
                    np.hypot(cl["lab"][1] - dom["lab"][1], cl["lab"][2] - dom["lab"][2])
                )
                d_E = float(np.linalg.norm(cl["lab"] - dom["lab"]))
                if d_ab >= 12.0 or d_E >= self.delta_e_multi:
                    eff_sec += cl["weight"]
        tau = self.cat_tau_multi.get(group, self.tau_multi_m3)
        pred_c = 12 if eff_sec >= tau else single_pred

        prediction = dict(
            status="ok",
            color_id=int(pred_c),
            soft_probs11=[float(x) for x in soft_probs[1:12]],
            eff_sec=float(eff_sec),
            calibrated_probability=None,
            algorithm_id=M4_ALGORITHM_ID,
        )
        return prediction, palette_clusters


class Cv2KMeansMLPPredictor:
    """Fast OpenCV cv2.kmeans (KMEANS_PP_CENTERS, cap 2000) + retrained T4 MLP runtime."""

    def __init__(
        self,
        checkpoint_path: str | Path,
        device: str = "cpu",
        expected_sha256: str | None = None,
    ):
        import torch

        path = Path(checkpoint_path)
        if not path.is_file():
            raise FileNotFoundError(f"cv2.kmeans MLP checkpoint not found: {path}")
        _verify_sha256(path, expected_sha256)
        artifact = torch.load(path, map_location="cpu", weights_only=True)
        self.mean = np.asarray(artifact["mean"], dtype=np.float32)
        self.scale = np.asarray(artifact["scale"], dtype=np.float32)
        if (
            self.mean.shape != (62,)
            or self.scale.shape != (62,)
            or not np.isfinite(self.mean).all()
            or not np.isfinite(self.scale).all()
            or np.any(self.scale <= 0)
        ):
            raise ValueError("Invalid cv2.kmeans MLP normalization statistics")
        self.torch = torch
        self.device = device
        self.model = torch.nn.Sequential(
            torch.nn.Linear(62, 64),
            torch.nn.ReLU(),
            torch.nn.Linear(64, 32),
            torch.nn.ReLU(),
            torch.nn.Linear(32, 12),
        )
        self.model.load_state_dict(artifact["state_dict"], strict=True)
        self.model.to(device).float().eval()

    def extract_features(
        self, pixels_rgb: np.ndarray, n_clusters: int = 4
    ) -> SimpleGarmentFeatures:
        n_pixels = len(pixels_rgb)
        if n_pixels == 0:
            return SimpleGarmentFeatures(
                total_pixels=0,
                clusters=[],
                feature_vector_58d=np.zeros(58, dtype=np.float32),
            )
        pixels_lab = _srgb_to_cielab(pixels_rgb)
        pixels_hsv = _srgb_to_hsv(pixels_rgb)
        med_rgb = np.median(pixels_rgb, axis=0).astype(np.uint8)
        med_lab = tuple(float(x) for x in np.median(pixels_lab, axis=0))
        med_hsv = tuple(float(x) for x in np.median(pixels_hsv, axis=0))

        k = min(n_clusters, max(1, n_pixels // 15))
        if n_pixels < 20 or k <= 1:
            centers = np.mean(pixels_lab, axis=0, keepdims=True).astype(np.float32)
            labels = np.zeros(n_pixels, dtype=np.int32)
        else:
            sample = (
                pixels_lab[np.linspace(0, n_pixels - 1, 2000, dtype=np.int64)]
                if n_pixels > 2000
                else pixels_lab
            )
            sample_f32 = np.ascontiguousarray(sample, dtype=np.float32)
            if float(np.ptp(sample_f32)) < 1e-4:
                centers = np.mean(pixels_lab, axis=0, keepdims=True).astype(np.float32)
                labels = np.zeros(n_pixels, dtype=np.int32)
            else:
                cv2.setRNGSeed(42)
                criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 15, 0.5)
                try:
                    _, s_labels, centers = cv2.kmeans(
                        sample_f32, k, None, criteria, 1, cv2.KMEANS_PP_CENTERS
                    )
                    centers = centers.astype(np.float32)
                    labels = (
                        s_labels.ravel().astype(np.int32)
                        if n_pixels <= 2000
                        else _assign_nearest_sq(pixels_lab, centers)
                    )
                except cv2.error:
                    uniq = np.unique(sample_f32, axis=0)
                    k2 = min(k, len(uniq))
                    if k2 <= 1:
                        centers = np.mean(pixels_lab, axis=0, keepdims=True).astype(np.float32)
                        labels = np.zeros(n_pixels, dtype=np.int32)
                    else:
                        cv2.setRNGSeed(42)
                        _, s_labels, centers = cv2.kmeans(
                            sample_f32, k2, None, criteria, 1, cv2.KMEANS_PP_CENTERS
                        )
                        centers = centers.astype(np.float32)
                        labels = (
                            s_labels.ravel().astype(np.int32)
                            if n_pixels <= 2000
                            else _assign_nearest_sq(pixels_lab, centers)
                        )

        bincounts = np.bincount(labels, minlength=len(centers))
        sorted_order = sorted(
            range(len(centers)),
            key=lambda i: (-int(bincounts[i]), *centers[i].tolist()),
        )
        clusters: list[ClusterInfo] = []
        for idx in sorted_order:
            if bincounts[idx] == 0:
                continue
            w = float(bincounts[idx]) / float(n_pixels)
            c_rgb_px = pixels_rgb[labels == idx]
            c_rgb = (
                np.median(c_rgb_px, axis=0).astype(np.uint8)
                if len(c_rgb_px) > 0
                else med_rgb
            )
            clusters.append(
                ClusterInfo(
                    centroid_lab=centers[idx].astype(np.float32),
                    centroid_rgb=c_rgb,
                    weight=w,
                    hex_code=_rgb_to_hex(c_rgb[0], c_rgb[1], c_rgb[2]),
                )
            )

        prim = clusters[0]
        sec = (
            clusters[1]
            if len(clusters) > 1
            else ClusterInfo(
                prim.centroid_lab.copy(), prim.centroid_rgb.copy(), 0.0, prim.hex_code
            )
        )
        feats: list[float] = []
        for ch in range(3):
            feats.extend(np.percentile(pixels_lab[:, ch], [10, 25, 50, 75, 90]).tolist())
        for ch in range(3):
            feats.extend(np.percentile(pixels_hsv[:, ch], [10, 25, 50, 75, 90]).tolist())
        feats.extend(np.std(pixels_lab, axis=0).tolist())
        feats.extend(np.std(pixels_hsv, axis=0).tolist())
        for i in range(3):
            if i < len(clusters):
                feats.extend(clusters[i].centroid_lab.tolist())
                feats.append(clusters[i].weight)
            else:
                feats.extend([0.0, 0.0, 0.0, 0.0])
        delta_e_prim_sec = float(np.sqrt(np.sum((prim.centroid_lab - sec.centroid_lab) ** 2)))
        weight_ratio = float(sec.weight / (prim.weight + 1e-6))
        chroma_prim = float(np.sqrt(prim.centroid_lab[1] ** 2 + prim.centroid_lab[2] ** 2))
        chroma_sec = float(np.sqrt(sec.centroid_lab[1] ** 2 + sec.centroid_lab[2] ** 2))
        feats.extend(
            [
                delta_e_prim_sec,
                weight_ratio,
                prim.weight,
                sec.weight,
                chroma_prim,
                chroma_sec,
                float(n_pixels),
                float(med_lab[0]),
                float(med_hsv[1]),
                float(med_hsv[2]),
            ]
        )
        return SimpleGarmentFeatures(
            total_pixels=n_pixels,
            clusters=clusters,
            feature_vector_58d=np.array(feats[:58], dtype=np.float32),
        )

    def predict_from_features(
        self, features: SimpleGarmentFeatures, native_category: int
    ) -> dict:
        if native_category not in CATEGORIES:
            raise ValueError("Native garment category must be 5,7,9,12")
        if features.total_pixels == 0:
            return dict(
                status="no_data",
                color_id=0,
                softmax=None,
                calibrated_probability=None,
                algorithm_id=CV2_MLP_ALGORITHM_ID,
            )
        x = np.r_[
            features.feature_vector_58d,
            np.array([float(native_category == c) for c in CATEGORIES], np.float32),
        ]
        with self.torch.inference_mode():
            prob = (
                self.torch.softmax(
                    self.model(
                        self.torch.from_numpy((x - self.mean) / self.scale).to(
                            self.device
                        )[None]
                    ),
                    dim=1,
                )[0]
                .cpu()
                .numpy()
            )
        if not np.isfinite(prob).all():
            raise ValueError("Nonfinite model output")
        return dict(
            status="ok",
            color_id=int(prob.argmax() + 1),
            softmax=prob.tolist(),
            calibrated_probability=None,
            algorithm_id=CV2_MLP_ALGORITHM_ID,
        )
