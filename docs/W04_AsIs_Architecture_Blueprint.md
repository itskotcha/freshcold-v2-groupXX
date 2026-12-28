# As-Is Architecture Blueprint: ColdStore-v1

ENGSE209 · LAB-ENGSE209-W04 · FreshCold-v2

ไฟล์ที่วิเคราะห์: `coldstore_legacy.py` (331 บรรทัด, 8 ฟังก์ชัน, tag `v1.0.0-baseline`, SHA ของไฟล์ `70e56709562e`)

ข้อมูลประกอบ: [static_analysis_summary.txt](static_analysis_summary.txt) สร้างจาก [analyze_legacy.py](analyze_legacy.py)

เอกสารนี้บันทึกระบบตามที่เป็นอยู่ ยังไม่ใช่แบบที่จะปรับปรุง เลขบรรทัดทุกจุดอ้างจากไฟล์ข้างต้น

## Executive Overview

ColdStore-v1 เป็นสคริปต์ Python ไฟล์เดียวที่รวมหน้าจอ กฎธุรกิจ และการเขียนไฟล์ไว้ด้วยกัน ฟังก์ชันส่วนใหญ่ใช้ข้อมูลคลังชุดเดียวกันผ่านตัวแปรระดับโมดูล ข้อจำกัดที่กระทบคลังมากที่สุดคือการตัดสต็อกโดยไม่มี lock และการเขียนทับไฟล์ข้อมูลโดยตรง

ข้อมูลเดินทางดังนี้ `coldstore_data.json` → `json.load()` (93) → `global_inventory` (95) → ฟังก์ชันของแต่ละเมนูอ่านหรือแก้ค่า → `json.dump()` เขียนกลับทั้งไฟล์ (111) โปรแกรมอ่านไฟล์เพียงครั้งเดียวตอนเริ่ม หลังจากนั้นใช้ค่าในหน่วยความจำตลอด

## 1. As-Is Call Graph

ตัวเลขบนเส้นคือบรรทัดที่เรียก

```mermaid
flowchart TD
    entry(["__main__ (330)"]) -->|331| main["main_menu()<br/>294-328"]

    main -->|295| load["load_data_from_disk()<br/>87-104"]
    main -->|"เมนู 1 (313)"| view["view_inventory_status()<br/>274-291"]
    main -->|"เมนู 2 (315)"| inbound["process_inbound()<br/>117-178"]
    main -->|"เมนู 3 (317)"| outbound["process_outbound_order()<br/>180-214"]
    main -->|"เมนู 4 (319)"| sensor["simulate_sensor_telemetry()<br/>217-271"]
    main -->|"เมนู 5 (321), เมนู 6 (325)"| save["save_data_to_disk()<br/>106-114"]

    load -->|"101 อ่านไฟล์ไม่สำเร็จ, 103 ไม่มีไฟล์"| init["init_system_data()<br/>24-84"]
    load -->|"104 ไม่มีไฟล์"| save
    inbound -->|"134 ล็อตเดิม, 172 ล็อตใหม่"| save
    outbound -->|208| save
    sensor -->|270| save

    save -->|"110-111 เขียนทับทั้งไฟล์"| file[("coldstore_data.json")]
    file -.->|"92-93 อ่าน"| load

    classDef hot fill:#fde2e2,stroke:#b42318,color:#111
    class save,outbound hot
```

`save_data_to_disk()` ถูกเรียก 7 จุด จาก 5 ฟังก์ชัน จึงเป็นจุดที่ผลกระทบกว้างที่สุดเมื่อแก้โค้ด ส่วน `view_inventory_status()` เป็นเมนูเดียวที่ไม่เขียนไฟล์

<!--break-->

## 2. As-Is Module Diagram

ระบบไม่มีคลาส แผนภาพนี้จึงใช้กล่องเดียวแทนโมดูล `coldstore_legacy` ทั้งไฟล์

```mermaid
classDiagram
    class coldstore_legacy {
        <<module>>
        +dict global_inventory
        +list global_sensors
        +list global_system_logs
        +str global_current_user
        +bool global_is_locked
        +str DATA_FILE_PATH
        +init_system_data() None
        +load_data_from_disk() None
        +save_data_to_disk() None
        +process_inbound() None
        +process_outbound_order() None
        +simulate_sensor_telemetry() None
        +view_inventory_status() None
        +main_menu() None
    }
    class coldstore_data_json {
        <<file>>
    }
    class standard_library {
        <<modules>>
        sys
        os
        json
        time
        datetime
        random
    }
    coldstore_legacy ..> coldstore_data_json : อ่านและเขียน
    coldstore_legacy ..> standard_library : import
```

| ตัวแปรระดับโมดูล | ฟังก์ชันที่อ่าน | ฟังก์ชันที่เปลี่ยนค่า |
|---|---|---|
| `global_inventory` | ทุกฟังก์ชันที่ทำงานกับสต็อก (111, 129, 135, 187, 191, 256, 281) | `init_system_data` (27), `load_data_from_disk` (95), `process_inbound` (133, 157), `process_outbound_order` (206 ผ่านตัวแปร `item`), `simulate_sensor_telemetry` (263 ผ่านตัวแปร `prod`) |
| `global_sensors` | ไม่มี | `simulate_sensor_telemetry` (252) |
| `global_current_user` | `main_menu` (300) | ไม่มี |
| `DATA_FILE_PATH` | `load_data_from_disk` (90, 92), `save_data_to_disk` (110), `main_menu` (300) | ไม่มี |
| `global_system_logs`, `global_is_locked` | ไม่มี | ไม่มี (ประกาศไว้แต่ไม่ถูกใช้) |

บรรทัด 206 และ 263 แก้คลังผ่านตัวแปรท้องถิ่นที่ชี้ไปยัง dict เดิม การค้นหาเฉพาะคำว่า `global_inventory` จึงมองไม่เห็นสองจุดนี้

<!--break-->

## 3. As-Is Data Model

ข้อมูลจริงเป็น Python dict ชื่อ `InventoryItem` และ `SensorReading` ตั้งขึ้นเพื่ออธิบายโครงสร้าง ไม่มีชื่อนี้ในโค้ด

```mermaid
erDiagram
    InventoryItem }o..o{ SensorReading : "จับคู่ด้วย zone_id (257)"
    InventoryItem {
        str sku PK "คีย์ของ global_inventory"
        str name
        str category "VACCINE, MEDICINE, FOOD"
        int quantity
        str unit
        float price_per_unit
        str zone_id
        float temp_min
        float temp_max
        str mfg_date "YYYY-MM-DD"
        str base_expiry_date "YYYY-MM-DD"
        str current_expiry_date "YYYY-MM-DD"
        int degradation_penalty_hours
    }
    SensorReading {
        str reading_id "SENS-REC-สุ่ม 4 หลัก"
        str zone_id
        float temperature
        float humidity
        str timestamp "YYYY-MM-DD HH:MM:SS"
    }
```

- `sku` เป็นคีย์ของ dict ชั้นนอก ไม่ได้เก็บซ้ำเป็นฟิลด์ข้างใน
- เส้นประหมายถึงความสัมพันธ์ที่เกิดจากการเทียบ `zone_id` ขณะรัน ไม่มี foreign key และไม่มีตารางโซน
- `reading_id` สุ่มจาก 1000 ถึง 9999 (245) จึงซ้ำกันได้ ไม่ถือเป็น primary key
- วันที่ทุกช่องเป็นข้อความ โค้ดไม่ตรวจรูปแบบตอนรับเข้า (153–154)
- `InventoryItem` ถูกบันทึกลง `coldstore_data.json` แต่ `SensorReading` อยู่ในหน่วยความจำเท่านั้นและหายเมื่อปิดโปรแกรม

<!--break-->

## 4. As-Is Sequence Diagram: Race Condition ใน `process_outbound_order()`

ตัวอย่างใช้ `VAC-COV-001` ซึ่งมี 1,200 ขวด และมีคำสั่งเบิก 1,000 ขวดเข้ามาพร้อมกันสองรายการ

```mermaid
sequenceDiagram
    actor A as ผู้เบิก A
    actor B as ผู้เบิก B
    participant P as process_outbound_order()
    participant M as global_inventory
    participant D as coldstore_data.json

    A->>P: เบิก 1,000 (197)
    P->>M: A ตรวจ quantity >= 1,000 (203)
    M-->>P: 1,200 ผ่าน
    B->>P: เบิก 1,000 (197)
    rect rgb(253, 226, 226)
        Note over P,M: ช่วงเสี่ยง time.sleep(0.5) บรรทัด 205<br/>ตรวจแล้วแต่ยังไม่ตัดยอด และไม่มี lock
        P->>M: B ตรวจ quantity >= 1,000 (203)
        M-->>P: ยังเป็น 1,200 จึงผ่านเช่นกัน
    end
    P->>M: A ตัดยอด 1,000 (206)
    Note right of M: เหลือ 200
    P->>D: save_data_to_disk() (208)
    P-->>A: SUCCESS (209)
    P->>M: B ตัดยอด 1,000 (206)
    Note right of M: เหลือ -800
    P->>D: save_data_to_disk() (208)
    P-->>B: SUCCESS (209)
```

**ผลทดลอง:** เรียก `process_outbound_order()` จากสอง thread พร้อมกัน เบิกรายการละ 1,000 ขวด ทั้งสองรายการขึ้น SUCCESS และยอดสุดท้ายเป็น -800

**ขอบเขตของปัญหา:** โปรแกรมปัจจุบันเป็น CLI แบบ thread เดียว ผู้ใช้คนเดียวจึงยังไม่เจอเหตุการณ์ในแผนภาพนี้ ปัญหาจะเกิดเมื่อฟังก์ชันเดิมถูกเรียกพร้อมกัน เช่น นำไปต่อกับ Web/API ส่วนการเปิดโปรแกรมสองหน้าต่างในวันนี้มีความเสี่ยงอีกแบบ แต่ละหน้าต่างโหลดคลังครั้งเดียวตอนเริ่ม (295) แล้วเขียนทับทั้งไฟล์ (111) ผู้ที่บันทึกทีหลังจึงลบยอดของอีกฝ่าย

<!--break-->

## 5. Identified Architectural Hotspots

| อันดับ | ระดับ | จุด | เหตุผลทางเทคนิค | ผลต่อคลัง |
|---|---|---|---|---|
| 1 | **High** | ตัดสต็อกโดยไม่มี lock<br/>`process_outbound_order()` 203–208 | การตรวจยอด (203) กับการตัดยอด (206) แยกกัน และมี `time.sleep(0.5)` คั่น (205) `global_is_locked` (20) มีอยู่แต่ไม่ถูกใช้ | เบิกเกินสต็อกและยอดติดลบ |
| 2 | **High** | เขียนไฟล์แบบไม่ atomic<br/>`save_data_to_disk()` 109–114 และ `load_data_from_disk()` 97–101 | `open("w")` ล้างไฟล์ก่อนเขียน หากหยุดกลางทางไฟล์จะเสีย ครั้งต่อไปโปรแกรมโหลดข้อมูลตัวอย่างแทน และเขียนทับไฟล์จริงเมื่อบันทึก นอกจากนี้ `except` (113) ไม่ส่งข้อผิดพลาดกลับ ผู้เรียกจึงยังขึ้น SUCCESS แม้บันทึกไม่ได้ | ข้อมูลคลังหายหรือถูกแทนด้วยข้อมูลตัวอย่าง |
| 3 | **High** | ลูปเซนเซอร์แก้ข้อมูลสินค้าโดยตรง<br/>`simulate_sensor_telemetry()` 256–266 | บวกโทษ 24 ชั่วโมงทุกครั้งที่อ่านได้เกินเกณฑ์ (263) โดยไม่ดูระยะเวลาจริง และไม่ปรับ `current_expiry_date` ส่วนประวัติเซนเซอร์ไม่ถูกบันทึกลงไฟล์ | วันหมดอายุที่แสดงไม่สะท้อนความเสียหาย และไม่มีหลักฐานอุณหภูมิย้อนหลัง |
| 4 | **Medium** | สถานะร่วมระดับโมดูล<br/>`global_inventory` 16 | 5 ฟังก์ชันเปลี่ยนข้อมูลนี้ได้ โดยสองจุดแก้ผ่านตัวแปรท้องถิ่น (206, 263) | แก้จุดหนึ่งกระทบจุดอื่น และทดสอบแยกฟังก์ชันได้ยาก |
| 5 | **Medium** | UI ปนกับกฎธุรกิจ<br/>`process_inbound()` 117–178 | ฟังก์ชันยาวที่สุด (62 บรรทัด) รวม `input()`, เกณฑ์อุณหภูมิ (146–151) และการบันทึกไว้ด้วยกัน จำนวนรับเข้า (131, 140) ไม่ตรวจค่าติดลบ | รับค่าติดลบเข้าคลังได้ และเปลี่ยนเป็น Web/API ได้ยาก |

ควรเริ่มแก้จากอันดับ 1 และ 2 เพราะทำให้ยอดคลังผิดหรือหายโดยผู้ใช้ไม่รู้ตัว ก่อนแก้ควรเขียน characterization test เก็บพฤติกรรมเดิมไว้
