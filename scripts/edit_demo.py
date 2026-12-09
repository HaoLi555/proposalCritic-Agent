"""Edit the recorded video according to explicit source intervals and captions.

Usage: python scripts/edit_demo.py path/to/edit-plan.json
The plan records every cut and playback speed; no model replies are reconstructed.
"""
import json
import subprocess
import sys
from pathlib import Path


def main(plan_path):
    plan_path=Path(plan_path).resolve()
    plan=json.loads(plan_path.read_text())
    root=plan_path.parent
    clips=root/'clips'
    clips.mkdir(exist_ok=True)
    font='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
    timeline=[]
    total=0
    for index, clip in enumerate(plan['clips']):
        source=root/clip.get('source',plan['source'])
        start,end=clip['start'],clip['end']
        speed=clip.get('speed',1)
        duration=(end-start)/speed
        caption=clip['caption']
        if speed!=1:
            caption+=f'  ｜ {speed:g} 倍速'
        textfile=clips/f'{index:02}.txt'
        textfile.write_text(caption)
        destination=clips/f'{index:02}.mp4'
        filters=(f'setpts=(PTS-STARTPTS)/{speed},fps=25,'
                 f'pad=1440:1080:0:0:color=0x0b1020,'
                 f'drawtext=fontfile={font}:textfile={textfile}:fontsize=27:'
                 f'fontcolor=white:x=(w-tw)/2:y=1020,format=yuv420p')
        subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-ss',str(start),
            '-t',str(end-start),'-i',str(source),'-an','-vf',filters,'-c:v','libx264',
            '-preset','fast','-crf','20','-threads','4',str(destination)],check=True)
        timeline.append({'start':round(total,2),'duration':round(duration,2),'caption':caption,
                         'source':clip.get('source',plan['source']),
                         'source_start':start,'source_end':end,'speed':speed})
        total+=duration
        print(f'Clip {index+1}/{len(plan["clips"])}: {caption}',flush=True)
    manifest=clips/'concat.txt'
    manifest.write_text('\n'.join(f"file '{(clips/f'{i:02}.mp4').as_posix()}'" for i in range(len(timeline))))
    destination=root/plan.get('output','ProposalCritic-demo.mp4')
    subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-f','concat','-safe','0',
                    '-i',str(manifest),'-c','copy','-movflags','+faststart',str(destination)],check=True)
    (root/'timeline.json').write_text(json.dumps(timeline,ensure_ascii=False,indent=2))
    print(f'Saved {destination} ({total:.1f}s)',flush=True)


if __name__=='__main__':
    main(sys.argv[1])
