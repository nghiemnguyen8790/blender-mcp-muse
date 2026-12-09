# Blender MCP cho Muse — Hướng dẫn mô tả sản phẩm

> **Sản phẩm:** Blender MCP for Muse — cầu nối để Muse điều khiển Blender bằng lời nói.
> **GitHub:** https://github.com/nghiemnguyen8790/blender-mcp-muse
> **Giấy phép:** MIT — dùng tự do, kể cả thương mại.
> **Phiên bản:** v1.0.0 (09/12/2026) — Blender 4.5.0, Python 3.10+.

---

## Video hướng dẫn

> 🎬 Video hướng dẫn sử dụng đang được làm **bằng chính Blender MCP Muse** (mọi cảnh 3D trong video đều là render thật qua MCP). Khi xong, video sẽ được đăng lên YouTube và nhúng ngay tại mục này.
>
> Link YouTube: *(sẽ cập nhật sau khi đăng video)*

---

## 1. Sản phẩm này là gì?

Blender MCP cho Muse là một cầu nối nhỏ, gọn, dễ đọc, cho phép bạn **nói chuyện với Muse bằng tiếng Việt trong khung chat, và Muse điều khiển Blender làm việc thay bạn**: dựng cảnh, gắn vật liệu, đặt đèn, đặt camera, render ảnh — rồi tự xem lại ảnh render để kiểm tra đẹp hay chưa.

Bạn không cần biết code Blender, không cần nhớ phím tắt. Bạn chỉ cần nói Muse muốn gì, ví dụ:

> "Tạo một khối đỏ, gắn vật liệu bóng nhẹ, đặt đèn studio, camera 50mm, render cho anh xem."

Muse làm hết, rồi đưa ảnh cho bạn xem.

## 2. Ai dùng được?

- **Người làm video 3D / hoạt hình:** dựng cảnh nhanh bằng lời nói, thử nhiều góc máy và ánh sáng mà không cần ngồi kéo chuột từng cái.
- **Người làm phim AI:** kết hợp với quy trình làm phim (kịch bản → scene → render → QA) để ra cảnh 3D nhất quán.
- **Người mới học Blender:** nhìn Muse làm từng bước là hiểu Blender hoạt động thế nào, học nhanh hơn đọc tài liệu khô.

## 3. Tính năng chính — 11 công cụ

| Công cụ | Làm gì |
|---|---|
| `ping_blender` | Kiểm tra Blender đã nối chưa, đang dùng phiên bản nào, scene có bao nhiêu vật |
| `get_scene_info` | Tóm tắt toàn bộ scene, hoặc xem chi tiết một vật cụ thể |
| `clear_scene` | Dọn sạch scene để bắt đầu mới |
| `execute_blender_code` | Chạy code Python trong Blender (có chế độ an toàn kiểm tra trước) |
| `create_primitive` | Tạo khối: cube, sphere, cylinder, cone, torus, plane, monkey |
| `apply_pbr_material` | Gắn vật liệu thật: màu, bóng kim loại, độ nhám, da mềm (subsurface) |
| `setup_studio_lighting` | Đèn studio chuẩn 3 điểm + đèn viền (key 400W ấm 45°, fill ~25%, rim 600W) |
| `setup_camera` | Camera 50mm chân dung / 85mm cận cảnh, có lấy nét theo chiều sâu (DOF) |
| `render_image` | Render ảnh bằng Eevee (nhanh) hoặc Cycles (đẹp, dùng AgX) |
| `look` | Chụp nhanh màn hình để Muse tự xem và nhận xét ảnh đẹp hay chưa |
| `save_blend` | Lưu file `.blend` |

**Điểm khác biệt so với các cầu nối khác:** đèn studio, vật liệu và camera đã được cài sẵn theo checklist làm đẹp của nhà mình — Muse không cần nhớ thông số, cứ gọi là ra đúng chuẩn.

## 4. Cách hoạt động (đơn giản)

```
Muse ──(MCP qua stdio)──> mcp_server.py ──(JSON qua TCP localhost:9877)──> Addon Blender
```

Chỉ có 2 phần, đều nằm trong repo:

1. **Addon Blender** (`addon/blender_mcp_muse.py`) — 1 file duy nhất. Cài vào Blender, bấm Start ở panel "Muse MCP" là xong.
2. **MCP server** (`server/mcp_server.py`) — chạy bằng Python, không cần cài thêm thư viện nào.

## 5. Cài đặt nhanh (Windows, 6 bước)

1. Cài Blender 4.5.0 trở lên: https://www.blender.org/download/
2. Cài Python 3.11 trở lên: https://www.python.org/downloads/ (nhớ tick "Add python.exe to PATH").
3. Tải code từ GitHub về, đặt ở chỗ cố định, ví dụ `C:\tools\blender-mcp-muse\`.
4. Mở Blender → Edit → Preferences → Add-ons → Install… → chọn file `addon/blender_mcp_muse.py` → bật addon lên. Trong khung 3D bấm phím `N` → tab **Muse MCP** → **Start Muse MCP Server**.
5. Trỏ Muse vào server — thêm vào file cấu hình MCP của Muse:
   ```json
   {
     "mcpServers": {
       "blender-muse": {
         "command": "python",
         "args": ["C:\\tools\\blender-mcp-muse\\server\\mcp_server.py"],
         "env": {"BLENDER_MCP_MUSE_SAFE_MODE": "1"}
       }
     }
   }
   ```
   Nhớ sửa đường dẫn đúng với chỗ bạn đặt code. Xong khởi động lại Muse.
6. Kiểm tra: hỏi Muse *"Blender đã nối chưa? Cho xem scene info."* — nếu Blender đang mở và addon đã chạy, Muse sẽ báo phiên bản và số vật trong scene.

Hướng dẫn đầy đủ (kể cả Linux/sandbox và xử lý lỗi): [docs/INSTALL.md](docs/INSTALL.md).

## 6. Dùng lần đầu — ví dụ thật

Mở Blender, bật addon, nối Muse xong, thử từng bước nhỏ:

**Bước 1 — Kiểm tra kết nối:**
> Blender đã nối chưa? Cho xem scene info.

**Bước 2 — Dựng một cảnh studio:**
> Tạo camera 50mm tại [4, -6, 3] nhìn về [0, 0, 1]. Thêm một khối đỏ tại [0, 0, 1], vật liệu PBR, độ nhám 0.5. Đặt đèn studio rồi render ảnh Eevee 1280×720, xem ảnh và nói anh chỗ nào chưa đẹp.

**Bước 3 — Sửa theo nhận xét:**
> Nhìn ảnh render đi. Núi nhìn như cột cờ — làm chân núi rộng ra và xếp chồng lên nhau. Render lại và cho anh xem ảnh mới.

**Bước 4 — Lưu lại:**
> Lưu file .blend cho anh.

**Nguyên tắc làm việc:** làm từng bước nhỏ, sau mỗi bước bảo Muse `look` để xem ảnh thật rồi mới làm tiếp. Đừng nhờ làm cả bộ phim trong một câu — một cảnh, render, kiểm tra, rồi mới sang cảnh sau.

Ví dụ đầy đủ hơn: [examples/prompt-examples.md](examples/prompt-examples.md).

## 7. An toàn — đã làm sẵn cho bạn

- **Chế độ an toàn mặc định BẬT.** Code chạy trong Blender được kiểm tra trước: chặn đọc/ghi file bừa bãi, chặn chạy chương trình khác, chặn mạng. Việc Blender bình thường vẫn chạy đủ.
- **Chỉ chạy trong máy của bạn.** Cầu nối chỉ nghe ở `127.0.0.1` (localhost), không mở ra mạng ngoài, không gửi dữ liệu đi đâu.
- **Lưu trước khi sửa lớn.** Scene quan trọng thì backup file `.blend` trước khi nhờ Muse sửa nhiều.

## 8. So sánh nhanh với repo gốc

Bản này lấy cảm hứng từ reel của Nguyễn Phước Vĩnh Hưng (15/10/2026), trong đó dùng repo [ahujasid/mcp-for-blender](https://github.com/ahujasid/mcp-for-blender) (~37.900★) để nối Gemini/Antigravity vào Blender. Repo đó làm cho Claude/Gemini, giấy phép GPL-3.0.

Bản nhà mình **tự viết lại từ đầu, không copy code**, khác ở 3 điểm:

- Làm riêng cho **Muse**, gắn sẵn checklist làm đẹp nhà mình (đèn 3 điểm + rim, PBR, camera 50/85mm, Eevee trước).
- **Giấy phép MIT** — gọn nhẹ, dùng thoải mái.
- **Code nhỏ, dễ đọc:** addon 1 file, server chỉ dùng thư viện chuẩn Python, không cần cài thêm gì.

## 9. Đã kiểm chứng thật (09/12/2026)

Trong sandbox với Blender 4.5.0: test MCP 16/16, test addon headless 16/16 (gồm kiểm tra hướng đèn + render Eevee, đã xem ảnh bằng mắt), test nối socket trực tiếp 12/13 — 1 lỗi duy nhất là do script test hết giờ chờ (render Eevee qua socket mất hơn 30 giây trong sandbox), file ảnh vẫn render xong và xem bằng mắt đạt. Cycles nặng chỉ nên chạy trên máy có GPU (RTX 3060), không chạy trong sandbox.

## 10. Lỗi thường gặp

| Gặp lỗi | Cách xử lý |
|---|---|
| `cannot reach Blender addon at 127.0.0.1:9877` | Mở Blender, bật addon, bấm Start ở panel Muse MCP |
| Server không chạy trong Muse | Dùng đường dẫn tuyệt đối tới python trong file cấu hình MCP |
| Lệnh đầu tiên lỗi, lệnh sau lại chạy | Bình thường — thử lại một lần, socket cần một lần "khởi động" |
| Không thấy addon trong Preferences | Bấm Install… chọn lại file `addon/blender_mcp_muse.py`, hoặc khởi động lại Blender |
| Cổng 9877 đã bị chiếm | Đổi cổng khác trong tùy chọn addon và biến `BLENDER_MCP_MUSE_PORT` |
| Render Cycles cực chậm | Đúng như thiết kế trên CPU/sandbox — dùng Eevee ở đó, Cycles để dành cho máy RTX 3060 |

## 11. Link

- GitHub: https://github.com/nghiemnguyen8790/blender-mcp-muse
- Hướng dẫn cài đặt chi tiết: [docs/INSTALL.md](docs/INSTALL.md)
- Ví dụ prompt: [examples/prompt-examples.md](examples/prompt-examples.md)
- Bản tiếng Anh: [README.md](README.md) · Bản tiếng Việt: [README.vi.md](README.vi.md)
- Giấy phép MIT: [LICENSE](LICENSE)
