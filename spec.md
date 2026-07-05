# Bead Pattern Generator (Artkal 221) Design Spec

## 1. Project Overview

### Goal

实现一个专业的拼豆图纸生成工具，将任意图片转换为 Artkal 221 色拼豆图纸。

输出效果要求接近淘宝/抖音商业图纸：

* 每个格子填充对应颜色
* 格子内显示 Artkal 色号（如 C12、H7）
* 带坐标轴
* 底部统计所有颜色数量
* 支持限制颜色数量（例如20色）
* 支持高质量颜色映射
* 支持导出 PNG/PDF

---

# 2. Functional Requirements

## Input

支持：

* jpg
* png
* webp
* bmp

支持任意尺寸图片。

例如：

```
800x1200
4096x4096
1024x768
```

---

## User Config

所有参数均支持 CLI 和 API。

| 参数           | 类型    | 默认              |
| ------------ | ----- | --------------- |
| input        | image | 必填              |
| output       | path  | 必填              |
| width        | int   | 必填              |
| height       | int   | 必填              |
| palette      | json  | artkal221.json  |
| max_colors   | int   | 20              |
| dither       | bool  | true            |
| quantizer    | enum  | median_cut      |
| color_metric | enum  | ciede2000       |
| crop_mode    | enum  | contain / cover |
| board_size   | int   | 29              |
| font_size    | int   | auto            |
| show_grid    | bool  | true            |
| show_axis    | bool  | true            |
| export_pdf   | bool  | false           |
| export_excel | bool  | false           |

Example：

```
python main.py \
    input.jpg \
    --width 49 \
    --height 52 \
    --max-colors 20 \
    --output output.png
```

---

# 3. Image Processing Pipeline

```
Load Image
      │
      ▼
Crop / Resize
      │
      ▼
Color Quantization
      │
      ▼
Palette Mapping
      │
      ▼
Optional Dithering
      │
      ▼
Pattern Matrix
      │
      ├── Statistics
      ├── PNG
      ├── PDF
      └── Excel
```

---

# 4. Resize Strategy

支持两种模式：

## contain

完整保留图片。

两侧补白。

类似 CSS：

```
object-fit: contain
```

---

## cover

铺满目标尺寸。

自动裁剪。

类似：

```
object-fit: cover
```

例如：

```
1024x768

↓

49x52
```

保持比例。

---

# 5. Color Quantization

目的：

将数百万颜色减少到 N 种颜色。

例如：

```
RGB

↓

20 Colors
```

支持：

## Median Cut（默认）

优点：

速度快

效果稳定

推荐。

---

## KMeans

适合照片。

缺点：

速度慢。

---

接口：

```
quantize(image,max_colors)

↓

RGB Palette[]
Reduced Image
```

---

# 6. Palette

项目使用：

```
artkal221.json
```

格式：

```json
[
    {
        "code":"C12",
        "rgb":[41,58,98]
    },
    {
        "code":"H7",
        "rgb":[10,10,10]
    }
]
```

字段：

```
code
rgb
lab
hex
name(optional)
```

lab 可启动时自动计算。

---

# 7. Color Mapping

禁止使用 RGB 欧氏距离。

必须：

```
RGB

↓

LAB

↓

CIEDE2000
```

寻找最近颜色。

接口：

```
findNearestColor(rgb)

↓

PaletteColor
```

返回：

```
C12
```

---

# 8. Dithering

支持：

```
Floyd-Steinberg
```

可关闭。

默认：

开启。

---

# 9. Pattern Matrix

输出二维矩阵。

例如：

```
[
["C12","C12","H7"],
["A18","A18","C12"]
]
```

尺寸：

```
height

×

width
```

---

# 10. Statistics

统计：

```
Counter
```

输出：

```
C12 1095

H7 311

H6 117
```

排序：

按数量降序。

---

# 11. PNG Renderer

输出风格：

参考淘宝商业图纸。

页面：

```
┌────────────────────────────┐
│ 标题                       │
├────────────────────────────┤
│                            │
│ 图纸                       │
│                            │
├────────────────────────────┤
│ Color Statistics           │
└────────────────────────────┘
```

---

## Grid

每格：

```
24~40 px
```

自动缩放。

---

## Cell

例如：

```
┌────────┐
│        │
│ C12    │
│        │
└────────┘
```

背景：

对应颜色。

文字：

自动：

```
if luminance<0.5

↓

white

else

↓

black
```

---

## Axis

顶部：

```
1 2 3 4 ...
```

左侧：

```
1
2
3
...
```

每10格：

红线。

其余：

灰线。

与淘宝图一致。

---

## Statistics Area

底部：

每种颜色：

```
┌──────────┐
│ C12 1095 │
└──────────┘
```

背景：

对应颜色。

自动换行。

显示：

```
Total Colors

20
```

```
Total Beads

1834
```

---

# 12. PDF Export

要求：

A4

300dpi

分页。

若：

```
100x100
```

自动拆页。

---

# 13. Excel Export

Sheet1：

图纸。

Sheet2：

统计。

Sheet3：

颜色信息。

---

# 14. Data Structures

Palette：

```python
class PaletteColor:

    code:str

    rgb:tuple

    lab:tuple

    hex:str
```

---

Cell：

```python
class Cell:

    x:int

    y:int

    color:PaletteColor
```

---

Pattern：

```python
class Pattern:

    width:int

    height:int

    cells:list[list[Cell]]
```

---

# 15. Module Layout

```
bead-pattern/

│

├── main.py

├── config.py

├── palette/

│      artkal221.json

│

├── image_loader.py

├── resize.py

├── quantizer.py

├── lab.py

├── ciede2000.py

├── mapper.py

├── dithering.py

├── statistics.py

├── renderer_png.py

├── renderer_pdf.py

├── renderer_excel.py

├── models.py

├── utils.py

└── tests/
```

---

# 16. Performance Targets

输入：

```
2000x2000
```

输出：

```
100x100
```

要求：

<2 秒。

内存：

<500MB。

---

# 17. Dependencies

```
Pillow

numpy

opencv-python

scikit-image

scikit-learn

reportlab

openpyxl

colormath（可选）
```

---

# 18. Testing

必须覆盖：

* 不同比例图片（横图、竖图、正方形）
* 小尺寸（16×16、32×32）
* 大尺寸（200×200 以上）
* 不同 `max_colors`（10、20、50、100）
* `contain` / `cover`
* 开启/关闭抖动
* PNG、PDF、Excel 输出一致性

---

# 19. Future Extensions（非本期）

* GUI（PySide6）
* Web UI（FastAPI + React）
* 自动人像优化（肤色优先）
* 多品牌色库（Hama、Perler、Nabbi）
* 自定义色库导入
* 多层拼板（29×29、58×58 自动分块）
* SVG 矢量导出
* AI 自动推荐最佳拼豆尺寸（根据图片复杂度推荐 32×32、49×52、64×64 等）
* 图纸编辑器（允许用户手动修改单个格子的色号）

## 20. 实现要求（Implementation Constraints）

为了保证生成效果与商业拼豆图纸一致，代码实现应遵循以下要求：

1. **算法可插拔**：颜色量化、颜色映射、抖动算法均采用接口抽象，方便未来替换或扩展。
2. **颜色数据独立**：Artkal 221 色库必须独立于代码，以 JSON 文件维护，不允许硬编码在逻辑中。
3. **渲染与算法解耦**：Pattern Matrix 是唯一的数据交换格式，Renderer 不参与颜色计算。
4. **可重复性**：同一输入图片和参数应始终生成一致的图纸（固定随机种子）。
5. **模块单元测试**：颜色映射、统计、分页、渲染等模块均需提供测试。
6. **代码风格**：采用类型注解（Type Hints）、数据类（`dataclass`）和 PEP 8 风格，便于后续维护。

> **关键说明：Artkal 221 色库不是公开标准。实现前需要准备一份完整的 `artkal221.json`（包含每个色号的 RGB 或 Lab 数据）。若无法获得官方数据，可通过已有色卡采样建立色库，但整个项目应保证色库可替换，不依赖特定来源。**
