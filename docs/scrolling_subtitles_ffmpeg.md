# Video Generation with Vertical Scrolling Subtitles

This guide explains how to add vertical scrolling subtitles using **ASS (Advanced SubStation Alpha)** together with `ffmpeg`.

## 1. Prepare the Input

- `image.jpg`: the picture book page
- `subtitles.ass`: ASS script containing your text and a `\move` command to scroll it

Ensure the Noto Sans CJK fonts are installed at `/usr/share/fonts/opentype/noto`.

The subtitle line can look like this:

```ass
Dialogue: 0,0:00:00.00,0:00:10.00,Default,,0,0,0,,{\move(540,1680,540,1080,2000,8000)}Your text here
```

## 2. Generate the Video

```bash
ffmpeg -y -loglevel error \
  -loop 1 -t 10 -i image.jpg \
  -filter_complex "color=size=1080x1920:color=black[base];[0:v]scale=1080:1080[img];[base][img]overlay=0:0[tmp];[tmp]subtitles=subtitles.ass:fontsdir=/usr/share/fonts/opentype/noto[out]" \
  -map "[out]" -r 30 -c:v libx264 -preset ultrafast -crf 25 -pix_fmt yuv420p output.mp4
```

The `\move` parameters ensure the text stays still for the first and last two seconds while scrolling in between.

