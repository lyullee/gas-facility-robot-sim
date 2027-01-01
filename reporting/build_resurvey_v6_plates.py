from pathlib import Path
import json
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parent;BASE=ROOT/'results/plant-models/rotterdam/gas-facilities-v6-resurvey';OUT=BASE/'report-plates';OUT.mkdir(exist_ok=True)
LABEL={'gas_pipeline':'가스배관','regulation_metering':'정압·계량','tank_storage':'저장탱크','compression_station':'압축기','vaporizer_supply':'기화·공급'}
STATUS={'approach_station_confirmed':'관측 위치 도착·확인','stalled':'정체','budget_complete':'240초 종료','body_collision':'몸체 접촉 중단','no_alarm_budget_complete':'무경보 종료'}
def font(n,b=False):return ImageFont.truetype('C:/Windows/Fonts/malgunbd.ttf' if b else 'C:/Windows/Fonts/malgun.ttf',n)
for case,title in LABEL.items():
 canvas=Image.new('RGB',(2500,2540),'white');d=ImageDraw.Draw(canvas);d.text((50,24),f'{title}  경보 후 재측정·접근',font=font(48,True),fill='#263e41')
 for col,robot in enumerate(['go2','g1']):
  x=50+col*1230;final=json.loads((BASE/'report-captures'/f'{case}_{robot}_final.json').read_text());d.text((x,101),f"{robot.upper()}  최종: {STATUS.get(final['status'],final['status'])}",font=font(31,True),fill='#263e41')
  for row,(stage,name) in enumerate([('alarm','경보'),('resurvey','재측정 중간'),('final','최종 상태')]):
   y=170+row*745;rec=json.loads((BASE/'report-captures'/f'{case}_{robot}_{stage}.json').read_text());name='중간 미도달, 최종 자세' if stage=='resurvey' and rec['retest_stations']==0 else name;d.text((x,y),f"{name}   t = {rec['capture_time_s']:.2f} s",font=font(32),fill='#263e41');im=Image.open(BASE/'report-images'/f'{case}_{robot}_{stage}.png');im=im.resize((1170,658),Image.Resampling.LANCZOS);canvas.paste(im,(x,y+50))
 d.text((50,2445),'첫 플랜지 누출 30 g/h, metec-se, 잡음 시드 17. 저장된 실제 관절 자세.',font=font(28),fill='#53676a');d.text((50,2490),'두 로봇은 별도 실행. 가스 구름을 표시한 영상이 아니며 수치 결과는 보고서 참조.',font=font(25),fill='#53676a');canvas.save(OUT/f'{case}_stages.png',dpi=(300,300))
print(json.dumps({'stage_comparison_plates':5}))
