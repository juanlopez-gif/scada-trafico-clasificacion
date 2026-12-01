#!/bin/bash
# uso: render.sh SALIDA [inicio] [duracion]
FF=$(python -c "import imageio_ffmpeg as m;print(m.get_ffmpeg_exe())")
D="C:/Users/javie/Desktop/Universidad/Master/master_2627/first_semester/ISE 571/final_project"
SHIFT=$(python -c "a,b=map(float,open('offsets.txt').read().split());print(round(a-b,3))")   # screencast va adelantado respecto al móvil
SS=${2:-0}; DUR=${3:-267.4}
SC_SS=$(python -c "print($SS+$SHIFT)")
"$FF" -v warning -stats -y -ss $SS -i "$D/Video móvil.mov" -ss $SC_SS -i "$D/screencast_4_rounds_3011.mp4" -t $DUR -filter_complex "\
[0:v]zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,tonemap=hable:desat=0,zscale=t=bt709:m=bt709:r=tv,format=yuv420p,scale=608:1080,setsar=1,fps=30[ph];\
[1:v]scale=1312:662,setsar=1,fps=30[sc];\
color=c=0x14181c:s=1920x1080:r=30[bg];\
[bg][ph]overlay=0:0:shortest=1[a];[a][sc]overlay=608:0[b];\
[b]drawbox=x=608:y=662:w=1312:h=4:color=0x00d7ff@0.8:t=fill,setpts=PTS-STARTPTS+$SS/TB,ass=captions.ass:shaping=simple,setpts=PTS-STARTPTS[v]" \
 -map "[v]" -map 0:a:0 -c:v libx264 -preset medium -crf 21 -pix_fmt yuv420p -c:a aac -b:a 128k -movflags +faststart "$1"
