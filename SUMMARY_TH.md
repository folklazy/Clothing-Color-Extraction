# สรุปผล Clothing Color Extraction สำหรับการส่งมอบและนำเสนอ

## ข้อสรุปหลัก
1. เปรียบเทียบ **7 วิธีสกัดสีเสื้อผ้า** บน 614 oracle garment regions ของ CCIHP:
   - **`T4 MLP (62→64→32→12)`** ได้ **Strict Accuracy สูงสุด `68.73%`** (`422/614`, Macro-F1 `52.55%`)
   - **`M4 (Category LAB Prototypes)`** ได้ **Macro-F1 สูงสุด `58.07%`** และ Strict Accuracy อันดับ 2 ที่ **`67.59%`** (`415/614`, ต่ำกว่า MLP เพียง `1.14 pp`)
2. ผลจับเวลา CPU แบบมาตรฐานเดียวกันครบทั้ง 7 วิธี (`COLOR_SEVEN_METHOD_CPU_TIMING_V2`, 1 ธ.ค. 2569) พิสูจน์ว่า:
   - **`M4` ใช้เวลาเฉลี่ยเพียง `2.29 ms/region`** บน CCTV600 (`2.34 ms` บน CCIHP) — **เร็วกว่า `T4 MLP` (`14.09 ms`) ถึง ~6.1×** เพราะ `T4 MLP` ติดคอขวดที่ `MiniBatchKMeans(n_init=3)` ขณะที่ `M4` ใช้ `scipy.kmeans2` และรับกลุ่มหยาบ `UPPER/LOWER` ได้ตรง ๆ
   - **`M1` (HSV Rules)** เร็วที่สุด (`0.43 ms/region`) แต่ Strict Acc ลดลงเหลือ `64.01%` และไม่มีคลัสเตอร์สีสำหรับแถบ Color Spectrum Bar
   - **`M5`** ช้าที่สุด (`146.33 ms/region`) เพราะใช้ tree ensemble 250+180 ต้น
3. ระบบ Web Application จึงอัปเกรดและยืนยันการใช้งาน **`M4` บน CPU** (`M4_SYSTEM_IMPACT_VERIFIED`, 1 ธ.ค. 2569) โดยยังคงรองรับการสลับกลับ `T4 MLP` ได้ผ่าน `BODY_COLOR_METHOD` และแยกแสดง **12 กลุ่มสีของ M4** ออกจาก **Observed RGB/HEX Palette (18 กลุ่มสี)** อย่างชัดเจน
