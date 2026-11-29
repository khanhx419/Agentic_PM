# Demo Hợp Nhất: Agentic SDLC Full 6 Pha & Hub-and-Spoke trên LangGraph

Hệ thống hợp nhất cả **2 tầng kiến trúc Hub-and-Spoke** trong cùng một thư mục duy nhất:
1. **Tầng Full SDLC 6 pha (`sdlc_engine/`, chuẩn Muhammad Awais 2026):** Nhận danh sách User Stories bất kỳ (`.json`, `.txt`, `.md`, `.csv`, `.docx`), điều phối qua `CoordinatorAgent` (Hub) và các Spoke (`StoryPlannerAgent`, `DeveloperAgent` FE/BE, `QaAgent`, `PmGovernanceAgent`), tính 3 chỉ số khoa học (`AV`, `SCR`, `GO`), xuất báo cáo 6 pha `BAO_CAO_SDLC_DELIVERABLES.md` và cho phép chạy thử trực tiếp giao diện React/TSX ngay trên trình duyệt (`/preview/<story_id>`).
2. **Tầng Lõi LangGraph + AST (`workflow.py`, `governance.py`):** Đồ thị `StateGraph(RunState)` điều phối từng bước qua `coordinator`, `planner`, `developer`, `qa`, `governance`, `repair`, `accept`, `stop` cùng bộ phân tích tĩnh AST không dùng `exec()`.

---

## Bắt đầu nhanh trên Windows

1. Có Python 3.11–3.13 (đã kiểm thử với Python 3.13).
2. Mở `cai-dat.cmd` một lần để tạo `.venv` và cài đặt thư viện trong `requirements.txt` (`langgraph`, `pydantic`, `requests`).
3. Mở `cau-hinh-api.cmd` để nhập `GEMINI_API_KEY` cục bộ vào `.env` (không gửi key vào chat hoặc commit lên GitHub).
4. Mở `start.cmd`, sau đó truy cập **http://127.0.0.1:8767/hub** (hoặc chạy CLI qua `chay-cli-full-sdlc.cmd`).

Nếu cổng 8767 đang bận:
```powershell
.venv\Scripts\python.exe app.py --port 8768
```

---

## Cấu trúc mã nguồn hợp nhất

### 1. Lõi LangGraph & Giao tiếp Web (`hub-and-spoke/`)
- `workflow.py`: Đồ thị `StateGraph(RunState)` với Hub `coordinator`, các Spoke (`planner`, `developer`, `qa`, `governance`, `repair`, `accept`, `stop`) và cổng cứng `gate_route`.
- `governance.py`: Bộ quét tĩnh AST (`scan`, `redact_code`) chặn secret viết cứng, hàm nguy hiểm và chạy test qua `qa_worker.py`.
- `pipeline.py`, `llm.py`, `store.py`, `config.py`: Định dạng prompt, gọi Gemini REST, lưu trạng thái SQLite, đọc `.env`.
- `app.py` & `web/`: Web Server localhost (cung cấp giao diện chính `/hub`, API `/api/full-sdlc`, `/api/parse-file`, `/api/sessions`, `/api/next` và `/preview/<story_id>`).

### 2. Engine Full SDLC 6 Pha (`hub-and-spoke/sdlc_engine/`)
- `core/coordinator.py`: `CoordinatorAgent` — Trục Hub điều phối vòng đời từng User Story và vòng lặp Self-Correction / Governance Remediation.
- `agents/story_planner.py`: `StoryPlannerAgent` — Phân rã yêu cầu, phân loại `FRONTEND`/`BACKEND`, gán điểm Fibonacci.
- `agents/developer_agent.py`: `DeveloperAgent` — Sinh code triển khai (`_impl.py` / `_impl.tsx`) và Unit Test (`_test.py` / `_test.tsx`) theo từng Story qua Gemini API (kèm fallback theo ngữ cảnh).
- `agents/qa_agent.py` & `tools/test_runner.py`: Kiểm tra cú pháp, unit test, độ bao phủ coverage.
- `agents/pm_governance.py` & `tools/security_scanner.py`: Kiểm toán SAST và luật kiến trúc theo 3 chế độ `OFF`, `BASIC`, `STRICT`.
- `core/metrics_logger.py` & `tools/file_writer.py`: Tính KPIs (`AV`, `SCR`, `GO`) và xuất `output/BAO_CAO_SDLC_DELIVERABLES.md` đủ 6 pha.
- `cli.py`: Điểm chạy dòng lệnh (`python -m sdlc_engine.cli --mode single --governance STRICT`).

---

## Tài liệu & Slide đi kèm

- [Giải thích chi tiết toàn bộ code](GIAI-THICH-TOAN-BO-CODE.md)
- [Slide Hub-and-Spoke](tai-lieu/SLIDE-HUB-AND-SPOKE.html)
- [Nguồn mã và phần bổ sung](tai-lieu/SOURCES-AND-CHANGES.md)
- [Luận văn Muhammad Awais (2026)](tai-lieu/Governing-Agentic-AI-SDLC-Project-Management-Framework.pdf)

---

## Kiểm thử toàn bộ hệ thống

```powershell
.venv\Scripts\python.exe -m unittest discover -s tests -v
.venv\Scripts\python.exe export_graph.py
```

Bao gồm:
- Bộ test LangGraph + AST (`tests/test_system.py`, `tests/test_workflow.py`).
- Bộ test Full SDLC 6 pha & công thức KPI (`tests/test_governance_suite.py`).
