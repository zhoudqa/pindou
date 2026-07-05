# 拼豆图纸生成器 · Bead Pattern Generator

将任意图片转换为 **Artkal 221 色（2.6mm Mini）拼豆图纸**，效果接近淘宝/抖音商业图纸：每格填色 + 色号、坐标轴、每 10 格红线、底部颜色统计，支持限色、CIEDE2000 高质量配色、Floyd-Steinberg 抖动，可导出 PNG / PDF / Excel。

提供两种使用方式：**Web 网页**（FastAPI，推荐给普通用户）和 **命令行 CLI**（适合批量脚本）。

---

## 功能特性

- **图片转拼豆**：JPG / PNG / WEBP / BMP，任意尺寸
- **高质量配色**：RGB→LAB + CIEDE2000 距离匹配（非 RGB 欧氏距离）
- **限色**：可指定颜色数量上限（如 20 色），支持 Median Cut / KMeans 量化
- **抖动**：Floyd-Steinberg，可开关，默认开
- **自动裁白边**：透明/白色背景自动裁切到内容区，并保留边距
- **裁剪模式**：`contain`（补白留全图）/ `cover`（铺满裁切），类 CSS `object-fit`
- **导出**：PNG（图纸+统计）、PDF（A4 分页）、Excel（图纸/统计/颜色信息三表）
- **可重复**：固定随机种子，同图同参结果一致
- **色库独立**：色库为 JSON 文件，可替换（Artkal / Hama / Perler 等）

---

## 处理流程

```
加载图片 → 裁切/缩放 → 颜色量化 → 色库映射 → (可选)抖动 → 图纸矩阵
                                                              ├→ 统计
                                                              ├→ PNG
                                                              ├→ PDF
                                                              └→ Excel
```

---

## 安装

需 Python 3.11+。

```bash
pip install -r requirements.txt
```

依赖：`fastapi`、`uvicorn`、`numpy`、`pillow`、`scikit-learn`、`reportlab`、`openpyxl`、`python-multipart`。

---

## 使用方式

### 1. Web 网页（推荐）

```bash
python server.py
# 默认监听 http://0.0.0.0:8000
```

浏览器打开 `http://localhost:8000`，上传图片、设置宽高/颜色数/抖动等参数，点击生成即可预览并下载。

前端为单文件 `static/index.html`（Apple 风格 UI，中英双语切换）。

#### API 接口

`POST /api/generate`，`multipart/form-data`：

| 字段         | 类型    | 默认     | 说明                          |
| ------------ | ------- | -------- | ----------------------------- |
| image        | file    | 必填     | 输入图片（≤30MB）             |
| width        | int     | 64       | 图纸列数                      |
| height       | int     | 64       | 图纸行数                      |
| preset       | string  | 48       | 颜色预设 ID（24/48/72/96/120/144/221）|
| dither       | bool    | true     | 是否开启抖动                  |
| crop_mode    | string  | contain  | `contain` / `cover`           |
| auto_trim    | bool    | true     | 自动裁切白边/透明边           |
| trim_margin  | int     | 2        | 内容外保留的空格层数          |
| export_pdf   | bool    | false    | 同时导出 PDF                  |
| export_excel | bool    | false    | 同时导出 Excel                |

示例：

```bash
curl -X POST http://localhost:8000/api/generate \
  -F "image=@photo.jpg" \
  -F "width=49" -F "height=52" \
  -F "preset=48" -F "dither=true" \
  -F "crop_mode=contain" -F "export_pdf=true"
```

返回：

```json
{
  "png": "/outputs/pattern_xxxx.png",
  "pdf": "/outputs/pattern_xxxx.pdf",
  "stats": { "width": 49, "height": 52, "colors": 20, "beads": 2418 }
}
```

> 限制：单 IP 10 次请求 / 60 秒；生成文件 10 分钟后自动清理。

### 2. 命令行 CLI

```bash
python main.py input.jpg \
  --width 49 --height 52 \
  --max-colors 20 \
  --output output.png
```

常用参数（完整见 `python main.py --help`）：

| 参数             | 说明                          | 默认        |
| ---------------- | ----------------------------- | ----------- |
| `input`          | 输入图片路径（位置参数，必填）| —           |
| `--output`       | 输出路径                      | `output.png`|
| `--width`        | 图纸列数（必填）              | —           |
| `--height`       | 图纸行数（必填）              | —           |
| `--preset`       | 颜色预设 ID（24/48/72/96/120/144/221）| 48    |
| `--dither`/`--no-dither` | 抖动开关               | 开          |
| `--quantizer`    | `median_cut` / `kmeans`       | median_cut  |
| `--color-metric` | `ciede2000` / `cie76`         | ciede2000   |
| `--crop-mode`    | `contain` / `cover`           | contain     |
| `--export-pdf`   | 同时导出 PDF                  | 关          |
| `--export-excel` | 同时导出 Excel                | 关          |
| `--trim`/`--no-trim` | 自动裁白边开关             | 开          |

---

## 色库数据

色库文件：`palette/artkal221.json`（Artkal Mini 2.6mm，221 色，来源 `M_MINI_Beads_RGB_Color_Chart_2025.pdf`）。

格式（`rgb` 必填，`lab` 加载时自动计算）：

```json
{
  "name": "Artkal Mini Beads 2.6mm",
  "colors": [
    { "code": "A1", "name": "Yellow/Orange 1", "rgb": [255, 246, 212], "hex": "#FFF6D4" }
  ]
}
```

- CLI 用 `--palette path/to/your.json` 指定自定义色库。
- 含 `H1` 透明色（无 `rgb` 字段）作为「不放豆」的空白格，不计入珠子数。
- 换品牌色库：按相同格式准备 JSON 即可，代码不依赖特定来源。

### 预设色板（presets/）

`presets/` 目录下是按官方在售套装拆分的子色板，便于用户仅加载自己拥有的颜色：

| 文件 | 颜色数 | 对应商品 |
|------|--------|----------|
| `preset24.json` | 24 | MB1000-24B（24色组合装） |
| `preset48.json` | 48 | MB1000-48B（48色组合装） |
| `preset72.json` | 72 | MB1000-72B（72色组合装） |
| `preset96.json` | 96 | MB1000-96B（96色组合装） |
| `preset120.json` | 120 | MB1000-120B（120色组合装） |
| `preset144.json` | 144 | MB1000-144B（144色组合装） |
| `preset221.json` | 221 | 全色（等同于 `palette/artkal221.json`） |

数据来源：Artkal 官方商店 [`M-2.6mm Multi-Color Combo`](https://www.artkalfusebeads.com/collections/m-2-6mm-multi-color-combo) 系列商品页面的 **Product Information** 折叠区中公布了每套包含的色号文字列表（非图片），通过浏览器自动化提取并整理至 `data/preset_codes.json`，再由 `tools/generate_presets.py` 生成各预设文件。

验证：每个预设文件中的色号均存在于 `palette/artkal221.json`，无重复、数量匹配，通过 `scripts/validate_presets.py` 校验。

---

## 项目结构

```
pindou/
├── server.py            # FastAPI Web 服务（网页 + /api/generate）
├── main.py              # CLI 入口
├── static/index.html    # 网页前端
├── config.py            # 参数与默认值
├── image_loader.py      # 图片加载（含透明通道）
├── autocrop.py          # 内容区检测与裁切
├── resize.py            # contain/cover 缩放
├── quantizer.py         # Median Cut / KMeans 量化
├── lab.py / ciede2000.py# RGB→LAB 与 CIEDE2000 色差
├── mapper.py            # 色库最近色匹配
├── dithering.py         # Floyd-Steinberg 抖动
├── models.py            # PaletteColor / Cell / Pattern 数据结构
├── statistics.py        # 颜色数量统计
├── renderer_png.py      # PNG 渲染（图纸 + 统计区）
├── renderer_pdf.py      # PDF 渲染（A4 分页）
├── renderer_excel.py    # Excel 渲染（三表）
├── palette_loader.py    # 色库加载
├── palette/artkal221.json
├── outputs/             # 运行时生成的文件（自动清理）
├── logs/usage.log       # Web 使用日志（按天轮转）
└── tests/               # 单元测试
```

---

## 部署（Nginx + Uvicorn）

生产环境用 Nginx 反代到 Uvicorn：

```bash
# 启动后端（后台运行，日志重定向）
nohup python3 -m uvicorn server:app --host 0.0.0.0 --port 8000 \
  >> /tmp/pindou-server.log 2>&1 &
```

Nginx 关键配置（需把真实客户端 IP 透传给后端）：

```nginx
server {
    listen 80;
    client_max_body_size 50M;

    location /api/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_read_timeout 60s;
    }
    location / { proxy_pass http://127.0.0.1:8000; proxy_set_header Host $host; proxy_set_header X-Real-IP $remote_addr; }
}
```

### 使用日志

Web 服务会把每次 `/api/generate` 记一行结构化 JSON 到 `logs/usage.log`（按天轮转，保留 30 天），含真实 IP、设备、参数、结果（颜色数/珠子数）、耗时、状态（`ok`/`too_large`/`rate_limited`/`server_error`）：

```
2026-07-05 18:04:26,649  {"ip":"1.2.3.4","status":"ok","width":49,"height":52,"colors":20,"beads":2418,"ms":333,...}
```

查看：

```bash
tail -f logs/usage.log
grep '"status": "ok"' logs/usage.log     # 仅成功的生成
```

---

## 测试

```bash
pip install pytest
pytest
```

覆盖：颜色映射、统计、不同比例/尺寸图片、不同预设尺寸（24/48/221）、`contain`/`cover`、抖动开关、多格式输出一致性。

---

## TODO

- [ ] **用 systemd 管理 uvicorn**：当前 uvicorn 以 `nohup` 裸跑（父进程为 init），无开机自启、崩溃不自动重启；且运行日志写在 `/tmp/pindou-server.log`，服务器重启后会被清空。计划改为 systemd service，实现：
  - 开机自启（`enable`）
  - 崩溃自动拉起（`Restart=always`）
  - 日志走 journald（`journalctl -u pindou`），不再依赖 `/tmp`
  - 迁移现有手动启动命令到 unit 文件

---

## 设计说明

- **算法可插拔**：量化、映射、抖动均接口抽象，便于扩展。
- **渲染与算法解耦**：`Pattern` 矩阵是唯一数据交换格式，渲染器不参与配色计算。
- **可重复性**：固定随机种子，同输入同参数结果一致。
- 详细设计见 `spec.md`。
