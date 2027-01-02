#!/usr/bin/env bash
set -euo pipefail

INPUT="${1:-final-silent-v2.mp4}"
OUTPUT="${2:-final-4k60-hdr10.mp4}"
METHOD="${3:-minterpolate}"

if [[ ! -f "$INPUT" ]]; then
  echo "input not found: $INPUT" >&2
  exit 2
fi

# 母版是 BT.709 SDR。zscale 负责线性化、BT.2020/PQ 转换，x265 输出 10-bit HDR10。
# minterpolate 提供高质量运动补偿插帧。资源受限时传入 copy，使用帧复制并在 README 中说明取舍。
if [[ "$METHOD" == "copy" ]]; then
  RATE_FILTER="fps=60"
  METHOD_NOTE="frame duplication via fps=60"
else
  RATE_FILTER="minterpolate=fps=60:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1"
  METHOD_NOTE="motion-compensated minterpolate"
fi

ffmpeg -hide_banner -y -i "$INPUT" \
  -vf "scale=3840:2160:flags=lanczos,${RATE_FILTER},zscale=matrixin=bt709:primariesin=bt709:transferin=bt709:matrix=bt2020nc:primaries=bt2020:transfer=smpte2084,format=yuv420p10le" \
  -c:v libx265 -preset medium -crf 18 -pix_fmt yuv420p10le \
  -x265-params "hdr10=1:repeat-headers=1:colorprim=bt2020:transfer=smpte2084:colormatrix=bt2020nc:max-cll=1000,400:master-display=G(13250,34500)B(7500,3000)R(34000,16000)WP(15635,16450)L(10000000,1)" \
  -color_primaries bt2020 -color_trc smpte2084 -colorspace bt2020nc \
  -metadata:s:v "master-display=G(13250,34500)B(7500,3000)R(34000,16000)WP(15635,16450)L(10000000,1)" \
  -metadata:s:v "max-cll=1000,400" -metadata "encoding_note=$METHOD_NOTE" \
  -c:a copy -movflags +faststart "$OUTPUT"

echo "wrote $OUTPUT using $METHOD_NOTE"
