# Blender MCP cho Muse

Điều khiển Blender từ **Muse / Koda** qua MCP: dựng cảnh bằng code, gắn
vật liệu PBR, set đèn studio, đặt camera, render Eevee/Cycles, rồi xem
lại ảnh để QA — tất cả từ khung chat.

GitHub: https://github.com/nghiemnguyen8790/blender-mcp-muse

> Bản nhà tự viết từ đầu (chỉ dùng thư viện chuẩn Python, MIT). Cảm hứng
> từ reel của Nguyễn Phước Vĩnh Hưng (15/10/2026) cho thấy
> [ahujasid/mcp-for-blender](https://github.com/ahujasid/mcp-for-blender)
> (GPL-3.0, ~37.900★) điều khiển Blender từ Gemini/Antigravity. Repo đó
> làm cho Claude/Gemini; bản này là cầu nối nhỏ, dễ đọc, làm riêng cho
> Muse và cho checklist làm đẹp nhà mình (đèn 3 điểm + rim, PBR,
> camera 50mm/85mm, render Eevee trước). Không copy code từ repo đó.

## Cách hoạt động

```
Muse ──(MCP qua stdio)──> mcp_server.py ──(JSON qua TCP localhost:9877)──> Addon Blender
                                                                                 (bpy)
```

2 phần, đều trong repo này:

1. **`addon/blender_mcp_muse.py`** — addon Blender 1 file. Mở socket TCP
   ở `127.0.0.1:9877` trong Blender, chạy lệnh JSON (tạo vật, vật liệu,
   đèn, camera, render, lưu file). Panel "Muse MCP" ở sidebar N, có nút
   Start/Stop.
2. **`server/mcp_server.py`** — MCP server chạy qua stdio (JSON-RPC 2.0,
   chỉ dùng thư viện chuẩn Python, không cần cài thêm gì). Mở 11 tool cho
   Muse, chuyển tiếp xuống addon. Safe mode mặc định BẬT.

## 11 tool

| Tool | Làm gì |
|---|---|
| `ping_blender` | Kiểm tra addon + phiên bản Blender, đếm object |
| `get_scene_info` | Tóm tắt scene; xem chi tiết 1 object bằng `root` |
| `clear_scene` | Xóa hết object (bắt đầu sạch; dùng đầu tiên khi mở scene mới) |
| `execute_blender_code` | Chạy code Python `bpy` (safe mode kiểm tra trước) |
| `create_primitive` | cube / sphere / cylinder / cone / torus / plane / monkey |
| `apply_pbr_material` | Vật liệu Principled BSDF: màu, metallic, roughness, subsurface |
| `setup_studio_lighting` | Đèn 3 điểm + rim (key 400W ấm 45°, fill ~25%, rim 600W) |
| `setup_camera` | Camera 50mm chân dung / 85mm cận, DOF tùy chọn |
| `render_image` | Render Eevee (mặc định) hoặc Cycles ra PNG; Cycles dùng AgX |
| `look` | Chụp nhanh Workbench để QA bằng mắt |
| `save_blend` | Lưu file `.blend` |

## Chạy nhanh

```bash
# 1. Cài addon vào Blender:
#    Edit > Preferences > Add-ons > Install... > addon/blender_mcp_muse.py > bật lên
#    Sidebar N > Muse MCP > Start Muse MCP Server

# 2. Trỏ Muse vào server (xem examples/muse-mcp-config.json):
{
  "mcpServers": {
    "blender-muse": {
      "command": "python3",
      "args": ["/absolute/path/to/blender-mcp-muse/server/mcp_server.py"],
      "env": {"BLENDER_MCP_MUSE_SAFE_MODE": "1"}
    }
  }
}

# 3. Hỏi Muse: "Blender đã nối chưa? Cho xem scene info."
```

Hướng dẫn đầy đủ: [docs/INSTALL.md](docs/INSTALL.md) (Windows + sandbox).
Ví dụ prompt: [examples/prompt-examples.md](examples/prompt-examples.md).

## Test

```bash
python3 tests/test_server.py                                   # test MCP, không cần Blender
blender -b --python tests/test_addon_headless.py -- /tmp/out/   # test addon + render Eevee
# test socket trực tiếp (Blender server ở :9877 + MCP qua stdio): xem log
# kiểm chứng trong skill (local-blender-mcp) — 12/13 PASS ngày 09/12/2026
# (1 timeout: render Eevee qua socket mất >30s trong sandbox; file PNG
# vẫn render xong — dùng timeout 120s cho lệnh render).
```

Đã kiểm chứng 09/12/2026 trong sandbox (Blender 4.5.0): test MCP 16/16,
test addon headless 16/16 (gồm kiểm tra hướng đèn + render Eevee, đã
xem ảnh bằng mắt: 1 khối đỏ, đúng khung hình), test socket trực tiếp
12/13 (xem ghi chú trên).

## An toàn

- **Safe mode mặc định BẬT.** Code `execute_blender_code` được kiểm tra
  bằng AST trước khi chạy: chặn ghi/đọc file (`open`), chạy chương trình
  khác/mạng (`os`, `sys`, `subprocess`, `socket`, `shutil`, `pathlib`,
  `urllib`, `requests`), `eval`/`exec`/`compile`/`__import__`/`input`.
  Việc Blender bình thường vẫn chạy được. Chỉ tắt khi chạy code do chính
  mình viết (`BLENDER_MCP_MUSE_SAFE_MODE=0`).
- **Chỉ localhost.** Socket của addon không có xác thực — mặc định bind
  `127.0.0.1`. Không mở port ra ngoài; không chạy trên máy không tin
  tưởng. Không mở file `.blend` lạ khi server đang chạy.
- **Lưu trước khi sửa lớn.** Server không tự sửa file của anh, nhưng agent
  thì có thể sửa nhầm. Scene quan trọng thì backup trước.
- **Không thu thập dữ liệu.** Cầu nối này không gửi gì đi đâu.

## Luật nhà đã gắn sẵn

- Checklist làm đẹp trong `local-blender-agent-skills` (đèn 3 điểm + rim,
  PBR có subsurface, 50mm/85mm, AgX) là mặc định trong
  `setup_studio_lighting` / `apply_pbr_material` / `setup_camera` —
  agent không cần nhớ số.
- Eevee trước. Cycles có sẵn nhưng chậm: đo trong sandbox ~11,5 phút/frame
  ở 720p — Cycles để dành cho máy RTX 3060.
- Sau mỗi lần sửa model/vật liệu: `look`, xem ảnh thật, sửa, lặp lại.
  Không báo "xong" khi chưa nhìn.

## License

MIT — xem [LICENSE](LICENSE). Bản tiếng Anh: [README.md](README.md).
