#!/usr/bin/env python3
from pathlib import Path
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
import textwrap
from matplotlib import font_manager

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'assets';OUT.mkdir(exist_ok=True)
font_manager.fontManager.addfont('/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc')
plt.rcParams['font.family']='Noto Sans CJK JP'
plt.rcParams['axes.unicode_minus']=False
plt.rcParams['svg.fonttype']='none'
GREEN='#184D47';BLUE='#31688E';ORANGE='#C47F2A';PALE='#F4F1EA';INK='#263238';GREY='#6B7280'
ARCH={
'R01':('Voluson：从换能器到产科自动化',['专用探头／矩阵容积探头','发射接收与波束形成','2D／3D／4D 与多普勒','SonoLyst\nSonoBiometry','医师复核与结构化报告'],'依据 K192159、K252328、K262393；不推断未公开芯片或 BOM'),
'R02':('LOGIQ：通用超声平台与 AI 工作流',['XDclear 探头','cSound 采集与波束形成','B 模式／多普勒／弹性成像','Auto Abdominal Suite','ViewPoint／开放数字平台'],'依据 K231966、K231989、K253366、K253370'),
'R03':('SIGNA：磁共振信号链与重建层',['磁体／梯度／射频发射','线圈与数字化接收','k 空间采集／欠采样','AIR Recon DL／Sonic DL','MRguidedPET／定量分析'],'依据 K233728、K243667、K253808、K261303'),
'R04':('Photonova Spectra：光子计数 CT 数据链',['Quantix 球管／准直','Deep Silicon 直接转换','8 能量仓高速采集','光谱与 UHD 重建','物质密度图／单能级图像'],'依据 K253520；80 mm 与 40 mm 配置共用核心技术'),
'R05':('Butterfly iQ3：半导体超声系统',['CMUT＋CMOS 阵列','探头内发射接收与 ASIC','USB 连接商用移动终端','iQ App／自动工具','云端管理与临床复核'],'依据 K232808、Yole 拆解；不推断代工厂或良率'),
'R06':('Hologic：乳腺断层与合成影像',['限角低剂量投影','直接转换探测器','DBT 薄层重建','C-View／Intelligent 2D','3DQuorum SmartSlices／AI'],'依据 P080003、P080003/S001、P080003/S008'),
'R07':('Alinity ci：模块化处理与共享调度',['样本／试剂管理 RSM','Alinity c 光度／电位法','Alinity i CMIA','共享系统控制 SCM','LIS／自动复检与审核'],'依据 K170316、K170317、K230790；峰值为模块口径'),
'R08':('Beckman Coulter：全实验室自动化',['样本九参数质量检查','离心／路由／优先级','DxC／DxI 分析模块','存储与复检召回','REMISOL／LIS／QC'],'依据 K190298、K221225；接口与软件是独立风险层'),
'R09':('影像 AI：从授权到真实采用',['数据与预期用途','510(k)／De Novo／PMA','本地工作流验证','部署监测与 PCCP','临床收益／支付／续约'],'FDA 清单不等于临床采用；支付不等于长期商业成功'),
'R10':('精准诊断：多模态证据融合',['组织／血液／影像样本','NGS／质谱／IVD／影像设备','分析验证与质控','算法与报告整合','伴随诊断／治疗选择／监测'],'RUO 与 IVD 分开；依据 P160045、K250159、K261143'),
}
TIMELINES={
'R01':[('2019','E6／E8／E10\nK192159'),('2025-05','Performance 16／18\nK250543'),('2025-11','Expert 18／20／22\nK252328'),('2026-10','Expert 新代际\nK261933'),('2026-11','Signature 16／18／20\nK262393')],
'R02':[('2023-11','LOGIQ E10\nK231966'),('2023-11','E10s／Fortis\nK231989'),('2023-12','Totus\nK232381'),('2026-01','Fortis／Totus\nK253366／K253370'),('2026-05','LOGIQ e\nK260398')],
'R03':[('2024-01','Champion\nK233728'),('2025-06','Sonic DL\nK243667'),('2026-03','Photonova\n（相邻 CT 路线）'),('2026-08','AIR Recon DL\nK253808'),('2026-11','SIGNA PET/MR\nK261303')],
'R04':[('2020','收购 Prismatic Sensors'),('2021-12','Revolution Apex\nK213715'),('2025-11','提交 PCCT 510(k)'),('2026-03','Photonova Spectra\nK253520'),('2026-06','Enhanced Boundary\nK253560')],
'R05':[('2017','初代 iQ 获清关'),('2020','CMOS 超声换能器专利'),('2022','iQ+\nK220068'),('2024-01','iQ3\nK232808'),('2024','Yole iQ3 拆解')],
'R06':[('2011','Selenia Dimensions 3D\nP080003'),('2013','C-View\nP080003/S001'),('2019','3DQuorum\nP080003/S008'),('2022','C-View 与 Intelligent 2D\n独立密度研究'),('2026','SmartSlices 多读者研究')],
'R07':[('2017','Alinity c／i\nK170316／K170317'),('2020','31 项分析性能研究'),('2023','ci 多模块\nK230790'),('2024','h-series\nK243283'),('2026','Alinity m BV／CV-TV\nK263046／K263045')],
'R08':[('2012','AU5800 独立评价'),('2019','DxA 5000\nK190298'),('2020','DxC 700 AU 独立评价'),('2022','DxI 9000\nK221225'),('2024–2025','FDA 软件／固件召回')],
'R09':[('2020','Viz.ai NTAP 案例'),('2024','AI PCCP 最终指导'),('2025-08','PCCP 指导更新'),('2026-06','AI 清单统计截止'),('2026-10','CARE Body CT\n进入 NTAP')],
'R10':[('2017','Oncomine Dx\nP160045'),('2023','Orbitrap Astral\n研究平台'),('2024','Astral 并行采集论文'),('2025','EXENT 诊断\nK250159'),('2026','EXENT 监测\nK261143')],
}

def architecture(rid,title,nodes,note):
 fig,ax=plt.subplots(figsize=(14,7.2),dpi=160);fig.patch.set_facecolor(PALE);ax.set_facecolor(PALE);ax.axis('off')
 ax.text(.04,.92,title,fontsize=23,fontweight='bold',color=GREEN,transform=ax.transAxes)
 xs=[.05+i*.19 for i in range(5)]
 for i,(x,label) in enumerate(zip(xs,nodes)):
  color=[GREEN,BLUE,BLUE,ORANGE,GREEN][i]
  box=FancyBboxPatch((x,.42),.15,.22,boxstyle='round,pad=0.012,rounding_size=0.015',fc='white',ec=color,lw=2,transform=ax.transAxes)
  ax.add_patch(box)
  wrapped='\n'.join(line for part in label.split('\n') for line in textwrap.wrap(part,13,break_long_words=False,break_on_hyphens=False))
  ax.text(x+.075,.53,wrapped,ha='center',va='center',fontsize=11.2,color=INK,transform=ax.transAxes)
  if i<4:
   ax.add_patch(FancyArrowPatch((x+.153,.53),(xs[i+1]-.003,.53),arrowstyle='-|>',mutation_scale=18,color=GREY,lw=1.6,transform=ax.transAxes))
 ax.text(.05,.29,'读图：箭头表示公开资料支持的功能链，不代表厂商未披露的物理布局。',fontsize=12,color=INK,transform=ax.transAxes)
 ax.text(.05,.20,note,fontsize=11,color=GREY,transform=ax.transAxes)
 ax.text(.05,.09,'MedRadar · US MEDTECH 001-D · '+rid,fontsize=10,color=GREY,transform=ax.transAxes)
 fig.savefig(OUT/f'{rid}-architecture.png',bbox_inches='tight',facecolor=PALE)
 fig.savefig(OUT/f'{rid}-architecture.svg',bbox_inches='tight',facecolor=PALE)
 plt.close(fig)

def timeline(rid,events):
 fig,ax=plt.subplots(figsize=(14,6.8),dpi=160);fig.patch.set_facecolor(PALE);ax.set_facecolor(PALE)
 ax.set_xlim(-.5,len(events)-.5);ax.set_ylim(-1.25,1.45);ax.axis('off')
 ax.text(-.35,1.25,'研发与监管时间轴',fontsize=23,fontweight='bold',color=GREEN)
 ax.plot(range(len(events)),[0]*len(events),color=GREY,lw=2)
 for i,(date,label) in enumerate(events):
  y=.62 if i%2==0 else-.72
  ax.scatter([i],[0],s=110,color=ORANGE,zorder=3)
  ax.plot([i,i],[0,y*.7],color=GREY,lw=1.2)
  ax.text(i,y,date,ha='center',fontsize=13,fontweight='bold',color=GREEN)
  ax.text(i,y-(.24 if y>0 else-.24),label,ha='center',fontsize=11,color=INK)
 ax.text(-.35,-1.12,'日期按 FDA 决定、论文或企业正式披露分别标注；产品代际不等于全部替代关系。',fontsize=10.5,color=GREY)
 fig.savefig(OUT/f'{rid}-timeline.png',bbox_inches='tight',facecolor=PALE)
 fig.savefig(OUT/f'{rid}-timeline.svg',bbox_inches='tight',facecolor=PALE)
 plt.close(fig)

def ai_chart():
 labels=['放射科','心血管','神经','麻醉','胃肠／泌尿','血液','其他']
 vals=[1230,154,73,30,27,22,78]
 fig,ax=plt.subplots(figsize=(13,7),dpi=160);fig.patch.set_facecolor(PALE);ax.set_facecolor(PALE)
 bars=ax.barh(labels[::-1],vals[::-1],color=[GREEN,BLUE,BLUE,ORANGE,BLUE,BLUE,GREY][::-1])
 ax.set_title('FDA AI 器械清单按主审专业分布（截至 2026-06）',loc='left',fontsize=19,fontweight='bold',color=GREEN,pad=18)
 ax.set_xlabel('授权记录数（条，不是独立算法数或装机数）')
 ax.spines[['top','right','left']].set_visible(False);ax.grid(axis='x',alpha=.18)
 for b,v in zip(bars,vals[::-1]):ax.text(v+15,b.get_y()+b.get_height()/2,f'{v:,}',va='center',fontsize=11)
 ax.text(0,-.18,'合计 1,614 条；放射科 1,230 条（76.2%）。来源：2026 年横断面研究对 FDA 清单的统计。',transform=ax.transAxes,fontsize=10.5,color=GREY)
 fig.subplots_adjust(left=.16,bottom=.22,right=.92,top=.85)
 fig.savefig(OUT/'R09-distribution.png',facecolor=PALE)
 fig.savefig(OUT/'R09-distribution.svg',facecolor=PALE)
 plt.close(fig)

for rid,(title,nodes,note) in ARCH.items():
 architecture(rid,title,nodes,note);timeline(rid,TIMELINES[rid])
ai_chart()
print('assets',len(list(OUT.glob('*.png'))))
