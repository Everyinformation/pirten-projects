# Coded Audio MV

这是为 `input.wav` 生成的纯代码音乐视频。画面由 NumPy 与 Pillow 绘制，经 FFmpeg 的 rawvideo 管道编码，没有使用外部图片、视频、字体或扩散模型。

## 音画同步原理

`analyze.py` 用标准库 `wave` 读取单声道 PCM，并用 NumPy 计算逐帧 RMS 包络、2048 点 STFT 的低/中/高频能量、谱通量 onset 和自相关 BPM。能量变化点切出连续段落。`render.py` 将这些数组按绝对时间插值到每个 24 fps 帧。低频控制核心半径，中频控制频谱柱和结构，高频控制星点与细节，onset 在局部时间窗内触发冲击环、闪光和粒子。纹理随机种子固定为 2027，因此同一时间点重复渲染得到相同像素。

## 分析结果

- 音频时长：174.417 秒
- 采样率：22050 Hz，单声道
- 估计 BPM：178.21
- onset 数量：364

| 段落 | 起始 | 结束 | 时长 |
|---|---:|---:|---:|
| intro | 0.00 | 28.21 | 28.21 |
| verse | 28.21 | 40.52 | 12.31 |
| chorus | 40.52 | 66.76 | 26.24 |
| verse | 66.76 | 87.75 | 20.99 |
| chorus | 87.75 | 125.16 | 37.41 |
| bridge | 125.16 | 154.04 | 28.89 |
| outro | 154.04 | 174.42 | 20.38 |

## 运行

```bash
python3 analyze.py
python3 render.py --output preview.mp4 --start 0 --end 12
python3 render.py --output video.mp4
ffmpeg -y -i video.mp4 -i input.wav -map 0:v:0 -map 1:a:0 \
  -c:v copy -c:a aac -b:a 192k -shortest -movflags +faststart final-mv.mp4
python3 verify.py
python3 -m unittest discover -s tests -p 'test*.py' -v
```

## 文件说明

- `analyze.py` 音频特征分析器
- `analysis.json` 分析数据
- `design.md` 段落视觉设计与同步映射
- `render.py` 确定性 NumPy/Pillow 渲染器
- `preview.mp4` 前 12 秒样片
- `video.mp4` 无声全片
- `verify.py` 同步验证器
- `verify.json` 验证结果
- `tests/` 单元测试
- `final-mv.mp4` 本地最终成片，不纳入 Git

## 验证结论

最终成片为 960×540、24 fps，音视频时长差约 0.083 秒。验证亮度与 RMS 包络相关系数为 0.8209。抽查 80 个 onset 时刻，53 个在 ±2 帧内，最大偏差 4 帧，平均绝对偏差 1.7 帧。
