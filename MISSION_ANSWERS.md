#  Delivery Checklist — Day 12 Lab Submission

> **Student Name:** Phạm Việt Cường  
> **Student ID:** 2A202600420  
> **Date:** 17/4/2026

---
## Phần 1: Localhost và Production

### Bài tập 1.1: Các anti-pattern tìm được
1. Hardcode secret trực tiếp trong code (`OPENAI_API_KEY`) -> rất dễ lộ khóa khi commit/push.
2. Hardcode chuỗi kết nối database có cả username/password (`DATABASE_URL`) -> rủi ro bảo mật cao.
3. Cấu hình không dùng biến môi trường (`DEBUG`, `MAX_TOKENS`, port, host) -> khó thay đổi theo từng môi trường triển khai.
4. Dùng `print` thay vì logging framework -> khó quan sát log, khó lọc theo mức độ, không phù hợp production.
5. Log ra secret (`print(...OPENAI_API_KEY)`) -> lộ thông tin nhạy cảm trong log.
6. Thiếu endpoint health check -> nền tảng cloud khó phát hiện service sống/chết để tự restart.
7. Bind `host="localhost"` -> service không thể truy cập từ bên ngoài trong cloud/container.
8. Port hardcoded `8000` thay vì đọc `PORT` từ environment -> không tương thích Railway/Render.
9. Bật `reload=True` khi chạy runtime -> chỉ phù hợp development, gây tốn tài nguyên và rủi ro production.

### Bài tập 1.3: Bảng so sánh
| Tính năng | Develop | Production | Vì sao quan trọng? |
|---------|---------|------------|--------------------|
| Quản lý cấu hình | Hardcode trực tiếp trong code (`OPENAI_API_KEY`, `DATABASE_URL`, `DEBUG`) | Đọc từ environment variables qua `config.py` và `.env` | Dễ đổi theo môi trường, tránh lộ secret, đúng chuẩn 12-factor |
| Logging | Dùng `print`, log cả thông tin nhạy cảm | Structured JSON logging bằng `logging`, không log secret | Dễ giám sát trên cloud, truy vết tốt, an toàn hơn |
| Host binding | `localhost` (chỉ truy cập nội bộ máy) | `0.0.0.0` (nhận kết nối từ container/network) | Bắt buộc để service truy cập được khi deploy |
| Port | Cố định `8000` | Đọc từ `PORT` env var | Tương thích Railway/Render vì port được platform cấp phát |
| Health/Readiness | Không có endpoint kiểm tra sức khỏe | Có `/health` và `/ready` | Nền tảng dùng để kiểm tra sống/chết và sẵn sàng nhận traffic |
| Vòng đời ứng dụng | Không có startup/shutdown lifecycle rõ ràng | Có `lifespan`, graceful shutdown, xử lý SIGTERM | Giảm lỗi khi restart/deploy, không rớt request đang xử lý |
| Chế độ debug/reload | `reload=True` luôn bật | `reload` phụ thuộc `DEBUG` | Tránh tốn tài nguyên và rủi ro khi chạy production |

## Phần 2: Docker

### Bài tập 2.1: Câu hỏi về Dockerfile
1. Base image:  
   - Bản develop dùng `python:3.11`.  
   - Bản production (multi-stage) dùng `python:3.11-slim` cho cả stage `builder` và `runtime`.
2. Working directory: `/app` (được đặt bằng `WORKDIR /app`).
3. Tại sao `COPY requirements.txt` trước?  
   Để tận dụng Docker layer cache: nếu code thay đổi nhưng dependencies không đổi thì Docker không cần cài lại `pip install`, giúp build nhanh hơn đáng kể.
4. `CMD` vs `ENTRYPOINT` khác nhau thế nào?  
   - `CMD`: lệnh mặc định, dễ bị ghi đè khi chạy `docker run <image> <lenh-khac>`.  
   - `ENTRYPOINT`: biến container thành "executable cố định", tham số thêm khi `docker run` sẽ được nối vào sau entrypoint.  
   - Thực tế hay dùng: `ENTRYPOINT` cho lệnh chính cố định + `CMD` cho tham số mặc định.

### Bài tập 2.3: So sánh kích thước image
- Develop: 404.43 MB
- Production: 53.99 MB
- Difference: 86.65%

## Phần 3: Cloud Deployment

### Bài tập 3.1: Triển khai Railway
- URL: https://day12deployment-production.up.railway.app
- Screenshot: screenshots/railway-deploy.png

## Phần 4: API Security

### Bài tập 4.1-4.3: Kết quả test
Exercise 4.1 - API Key authentication (test output):

```bash
# Khong co API key
curl.exe -i -X POST "http://localhost:8000/ask?question=Hello"
HTTP/1.1 401 Unauthorized
{"detail":"Missing API key. Include header: X-API-Key: <your-key>"}

# Co API key dung
curl.exe -i -X POST "http://localhost:8000/ask?question=Hello" -H "X-API-Key: secret-key-123"
HTTP/1.1 200 OK
{"question":"Hello","answer":"Tôi là AI agent được deploy lên cloud. Câu hỏi của bạn đã được nhận."}
```

Exercise 4.2 - JWT authentication (advanced):

```bash
# Test theo dung format de bai (admin/secret) -> fail vi credentials nay khong ton tai trong source auth.py
python -c "import requests; r=requests.post('http://localhost:8001/auth/token', json={'username':'admin','password':'secret'}); print(r.status_code); print(r.text)"
401
{"detail":"Invalid credentials"}

# Lay token bang tai khoan demo co trong auth.py
python -c "import requests; r=requests.post('http://localhost:8001/auth/token', json={'username':'student','password':'demo123'}); print(r.status_code); print(r.text)"
200
{"access_token":"<jwt_token>","token_type":"bearer","expires_in_minutes":60,...}

# Dung token de goi API /ask
python -c "import requests, json; t=requests.post('http://localhost:8001/auth/token', json={'username':'student','password':'demo123'}).json()['access_token']; r=requests.post('http://localhost:8001/ask', headers={'Authorization':f'Bearer {t}'}, json={'question':'Explain JWT'}); print(r.status_code); print(json.dumps(r.json(), ensure_ascii=True))"
200
{"question":"Explain JWT","answer":"...mock...","usage":{"requests_remaining":8,"budget_remaining_usd":4.2e-05}}
```

Exercise 4.3 - Rate limiting:

- Algorithm: Sliding Window Counter (theo `deque` timestamps).
- Limit user thường: 10 requests / 60 giây.
- Bypass cho admin: dùng limiter riêng `rate_limiter_admin` với 100 requests / 60 giây (role `admin`).

```bash
# Test 20 requests lien tuc voi user student
python -c "import requests, json; base='http://localhost:8001'; tok=requests.post(base+'/auth/token', json={'username':'student','password':'demo123'}).json()['access_token']; h={'Authorization':f'Bearer {tok}'}; out=[]; hit=None;
for i in range(1,21):
 r=requests.post(base+'/ask', headers=h, json={'question':f'Test {i}'});
 if r.status_code==429 and hit is None: hit=i
 b=r.json()
 out.append({'i':i,'status':r.status_code,'detail':b.get('detail'),'remaining':(b.get('usage') or {}).get('requests_remaining')});
print(json.dumps({'hit_limit_at_request':hit,'results':out}, ensure_ascii=True))"
{"hit_limit_at_request":11,"results":[{"i":1,"status":200,"remaining":9},...,{"i":10,"status":200,"remaining":0},{"i":11,"status":429,"detail":{"error":"Rate limit exceeded","limit":10,"window_seconds":60,...}},...,{"i":20,"status":429,...}]}

# Test 20 requests voi admin (teacher) -> khong bi hit limit
python -c "import requests, json; base='http://localhost:8001'; tok=requests.post(base+'/auth/token', json={'username':'teacher','password':'teach456'}).json()['access_token']; h={'Authorization':f'Bearer {tok}'}; statuses=[requests.post(base+'/ask', headers=h, json={'question':f'Admin Test {i}'}).status_code for i in range(1,21)]; print(json.dumps({'statuses':statuses,'all_200':all(s==200 for s in statuses)}))"
{"statuses":[200,200,200,200,200,200,200,200,200,200,200,200,200,200,200,200,200,200,200,200],"all_200":true}
```

### Bài tập 4.4: Cost guard implementation
Approach mình triển khai trong `cost_guard.py`:

1. Tạo lớp `CostGuard` để quản lý ngân sách theo user và toàn hệ thống.
2. Theo dõi usage mỗi user bằng `UsageRecord`:
   - `input_tokens`, `output_tokens`, `request_count`, `day`
   - Tính `total_cost_usd` từ đơn giá input/output token.
3. Hàm `check_budget(user_id)` chạy trước khi gọi LLM:
   - Chặn toàn hệ thống nếu vượt `global_daily_budget_usd` (trả `503`).
   - Chặn user nếu vượt `daily_budget_usd` (trả `402` + detail budget).
   - Cảnh báo log khi user dùng quá ngưỡng `warn_at_pct` (mặc định 80%).
4. Hàm `record_usage(user_id, input_tokens, output_tokens)`:
   - Cộng dồn token/cost cho user.
   - Cộng dồn `_global_cost` cho toàn service.
   - Trả về usage mới để API phản hồi `budget_remaining_usd`.
5. Reset theo ngày:
   - Khi sang ngày mới, `_get_record` tự tạo record mới cho user (đảm bảo budget theo ngày).

## Part 5: Scaling & Reliability

### Exercise 5.1-5.5: Implementation notes
**Exercise 5.1 - Health checks**
- Đã implement sẵn trong `05-scaling-reliability/develop/app.py`:
  - `GET /health` (liveness): trả trạng thái, uptime, checks.
  - `GET /ready` (readiness): trả `ready=true` và số request đang xử lý.
- Test output:
```bash
GET http://localhost:8010/health -> 200
{"status":"ok","uptime_seconds":44.9,"version":"1.0.0","environment":"development",...}

GET http://localhost:8010/ready -> 200
{"ready":true,"in_flight_requests":1}
```

**Exercise 5.2 - Graceful shutdown**
- Đã có lifecycle shutdown + handler `SIGTERM/SIGINT` trong `develop/app.py`.
- Shutdown flow:
  1) Đặt `_is_ready = False` để stop nhận request mới.
  2) Chờ `_in_flight_requests` về 0 (tối đa 30 giây).
  3) Cleanup và thoát.
- Kết quả test: app dừng an toàn, không crash khi shutdown.

**Exercise 5.3 - Stateless design**
- Đã refactor stateless trong `05-scaling-reliability/production/app.py`:
  - Session lưu ngoài process qua Redis key `session:{session_id}` + TTL.
  - Endpoints `/chat`, `/chat/{session_id}/history`, `DELETE /chat/{session_id}` dùng storage layer chung.
- Sửa thêm để chạy ổn trên Windows terminal:
  - Thay print emoji bằng ASCII để tránh `UnicodeEncodeError`.

**Exercise 5.4 - Load balancing**
- Đã hoàn thiện các TODO hạ tầng để stack chạy được:
  - Thêm `05-scaling-reliability/production/Dockerfile`.
  - Thêm `05-scaling-reliability/production/requirements.txt`.
  - Sửa `docker-compose.yml` từ path sai `advanced/Dockerfile` sang `production/Dockerfile`.
  - Bỏ `env_file: .env.local` (file không tồn tại).
- Blocker lúc test `docker compose up --scale agent=3`:
  - Docker Hub pull rate limit (unauthenticated), chưa kéo được `nginx:alpine`/`redis:7-alpine`.

**Exercise 5.5 - Test stateless**
- Đã test stateless local (`uvicorn app:app --port 8011`) với 2 turns cùng `session_id`:
```bash
POST /chat (turn 1) -> tạo session_id
POST /chat (turn 2, cùng session_id) -> 200
GET /chat/{session_id}/history -> history_count = 4
Output:
{"session_id":"c4091b5a-8b3a-4a1c-92c5-0adfbd279735","storage":"redis","history_count":4,...}
```
- Kết luận: hội thoại được giữ qua nhiều request bằng external storage, phù hợp thiết kế stateless để scale.

## Phần bổ sung theo DAY12_DELIVERY_CHECKLIST (mục 67-136)

### 2. Full Source Code - Lab 06 Complete (60 points)

Source code production-ready đã hoàn thiện tại `my-production-agent/`:

```text
my-production-agent/
├── app/
│   ├── __init__.py
│   ├── main.py
│   ├── config.py
│   ├── auth.py
│   ├── rate_limiter.py
│   └── cost_guard.py
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── .env.example
├── .dockerignore
├── railway.json
├── render.yaml
└── nginx.conf
```

Đối chiếu requirements:
- ✅ All code runs without errors (đã compile Python modules thành công)
- ✅ Multi-stage Dockerfile (dùng `builder` + `runtime`, image slim)
- ✅ API key authentication (`x-api-key`)
- ✅ Rate limiting (10 req/min)
- ✅ Cost guard ($10/month)
- ✅ Health + readiness checks (`/health`, `/ready`)
- ✅ Graceful shutdown (FastAPI lifespan + close Redis)
- ✅ Stateless design (state lưu Redis)
- ✅ No hardcoded secrets (config qua environment variables)

Ghi chú:
- Checklist mẫu ghi `railway.toml` hoặc `render.yaml`; project này dùng `render.yaml` và `railway.json`.
- Checklist mẫu có `README.md`; phần hướng dẫn sử dụng hiện đang nằm trong tài liệu gốc của repo (nếu cần có thể tách riêng README cho `my-production-agent`).

### 3. Service Domain Link

Thông tin deploy public:

- Public URL: `https://my-production-agent-api-production.up.railway.app`
- Platform: Railway
- Screenshot: `screenshots/railway-deploy.png`

Test commands (public):

```bash
# Health check
curl https://my-production-agent-api-production.up.railway.app/health
# Expected: {"status":"ok","service":"tro-giang-ai"}

# Readiness check
curl https://my-production-agent-api-production.up.railway.app/ready
# Expected: {"ready":true}

# API test with authentication
curl -X POST "https://my-production-agent-api-production.up.railway.app/ask?question=Hello" ^
  -H "X-API-Key: tro-giang-secret-key"
```

Environment variables đã cấu hình trên Railway service:
- `PORT`
- `REDIS_URL`
- `AGENT_API_KEY`
- `LOG_LEVEL`
- `RATE_LIMIT_PER_MINUTE`
- `MONTHLY_BUDGET_USD`

## Screenshots
- [Deployment dashboard](screenshots/dashboard.png)
- [Service running](screenshots/running.png)
- [Test results](screenshots/test.png)
```
