# Contributing

Cảm ơn bạn đã đóng góp cho trạm kiểm tra bìa sách. Hãy giữ mỗi thay đổi tập trung vào một vấn đề và phối hợp với các module liên quan khi sửa giao thức hoặc cấu trúc dữ liệu.

## Báo cáo vấn đề

Mở issue bằng mẫu phù hợp. Với lỗi, ghi các bước tái hiện, kết quả thực tế và mong đợi, module bị ảnh hưởng, môi trường cùng log đã loại thông tin nhạy cảm. Với đề xuất, nêu mục tiêu và tiêu chí hoàn thành. Không đính kèm ảnh camera, dữ liệu sách, thông tin thiết bị riêng hoặc credentials công khai.

## Nhánh và commit

Tạo nhánh từ `main` đã cập nhật:

```powershell
git switch main
git pull --ff-only
git switch -c feature/<module>-<task>
```

Dùng `feature/<module>-<task>`, `fix/<module>-<bug>`, `docs/<topic>` hoặc `chore/<task>`. Viết commit theo Conventional Commits: `type(scope): mô tả ngắn`, ví dụ `docs(readme): add setup notes`. Các type thường dùng gồm `feat`, `fix`, `docs`, `test`, `refactor` và `chore`.

## Kiểm tra và pull request

Chạy các kiểm tra phù hợp với phần đã sửa:

```powershell
python scripts/check_repository.py
python -B -m unittest discover -s tests -v
node --test tests/web/station_ui.test.js
git diff --check
```

Mở pull request vào `main`, mô tả thay đổi, loại thay đổi, kiểm tra đã chạy và giới hạn chưa kiểm tra. Phân biệt test phần mềm, mô phỏng, camera và phần cứng thật; ghi `NOT_RUN` khi chưa kiểm tra. Chỉ stage tệp liên quan; không commit môi trường ảo, dataset, ảnh riêng, weights, credentials hoặc output sinh ra. Xem [quy định dữ liệu](data/README.md) trước khi chia sẻ dữ liệu.
