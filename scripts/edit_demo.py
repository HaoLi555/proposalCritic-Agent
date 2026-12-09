"""Edit the recorded video according to explicit source intervals and captions.

Usage: python scripts/edit_demo.py path/to/edit-plan.json
The plan records every cut and playback speed; no model replies are reconstructed.
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path


def main(plan_path):
    plan_path=Path(plan_path).resolve()
    plan=json.loads(plan_path.read_text())
    root=plan_path.parent
    clips=root/plan.get('clips_dir','clips')
    clips.mkdir(exist_ok=True)
    font='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
    timeline=[]
    total=0
    for index, clip in enumerate(plan['clips']):
        source=root/clip.get('source',plan['source'])
        start,end=clip['start'],clip['end']
        speed=clip.get('speed',1)
        duration=(end-start)/speed
        caption=clip.get('caption','')
        if speed!=1:
            caption+=f'  ｜ {speed:g} 倍速'
        textfile=clips/f'{index:02}.txt'
        textfile.write_text(caption)
        destination=clips/f'{index:02}.mp4'
        if clip.get('reuse'):
            actual_duration=float(subprocess.check_output([
                'ffprobe','-v','error','-show_entries','format=duration',
                '-of','csv=p=0',str(source)],text=True).strip())
            if start != 0 or speed != 1 or abs(actual_duration-duration) > 0.02:
                raise ValueError('Reused clips must cover the entire original clip at its existing speed')
            shutil.copyfile(source,destination)
            timeline.append({'start':round(total,2),'duration':actual_duration,
                             'caption':caption,'source':clip['source'],
                             'source_start':0,'source_end':actual_duration,'speed':1,'reuse':True})
            total+=actual_duration
            print(f'Clip {index+1}/{len(plan["clips"])}: reused {source.name}',flush=True)
            continue
        filters=f'setpts=(PTS-STARTPTS)/{speed},fps=25,'
        if clip.get('clean_terminal'):
            filters+=('drawbox=x=34:y=72:w=650:h=25:color=0x0b1020:t=fill,'
                      'drawbox=x=113:y=110:w=320:h=28:color=0x1a253b:t=fill,'
                      f'drawtext=fontfile={font}:text=DeepSeek API:fontsize=13:fontcolor=0xaab6ce:x=118:y=116,')
        filters+='pad=1440:1080:0:0:color=0x0b1020,'
        if caption:
            filters+=(f'drawtext=fontfile={font}:textfile={textfile}:fontsize=27:'
                      f'fontcolor=white:line_spacing=6:expansion=none:x=(w-tw)/2:y=1000+(80-th)/2,')
        filters+='format=yuv420p'
        input_args=(['-loop','1','-framerate','25','-t',str(end-start),'-i',str(source)] if clip.get('still')
                    else ['-ss',str(start),'-t',str(end-start),'-i',str(source)])
        subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y',*input_args,'-an','-vf',filters,'-c:v','libx264',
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
    (root/plan.get('timeline','timeline.json')).write_text(json.dumps(timeline,ensure_ascii=False,indent=2))
    print(f'Saved {destination} ({total:.1f}s)',flush=True)


if __name__=='__main__':
    main(sys.argv[1])
