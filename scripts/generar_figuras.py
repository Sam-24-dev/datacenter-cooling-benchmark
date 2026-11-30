#!/usr/bin/env python3
"""Regenera las figuras con el CSV original Earth y los dos archivos ZIP EPW.
Uso: python generar_figuras.py --earth Earth_hourly.csv --singapur SGP.zip --guayaquil ECU.zip --out carpeta
Sin EnergyPlus; solo caracteriza datos de entrada. Requiere numpy y matplotlib.
"""
import argparse, csv, hashlib, io, json, zipfile
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import MultipleLocator, FuncFormatter
from collections import Counter

EARTH_SHA='6091f601f7d4f689f90f5cccb6e8e51e55ea8b47e4b3c22b294b6000a3873238'
EPW_SHA={'Singapur':'7db0f29857464a7ac2afb35e1e6f70d17bc0916fc15436ce7879f73ce36f6c94','Guayaquil':'2a6063b3138506573c5271f277e968447349c1dbefc8f9bc90a5ac03e07f692a'}

def epw(path, city):
    with zipfile.ZipFile(path) as z:
        names=[n for n in z.namelist() if n.lower().endswith('.epw')]
        assert len(names)==1
        raw=z.read(names[0]); assert hashlib.sha256(raw).hexdigest()==EPW_SHA[city], 'EPW distinto al auditado'
    rows=list(csv.reader(io.StringIO(raw.decode('utf-8-sig'))))
    records=rows[8:]; assert len(records)==8760
    assert len(set(tuple(r[1:4]) for r in records))==8760
    arr=np.array([[int(r[1]),float(r[6]),float(r[8])] for r in records])
    assert np.isfinite(arr).all() and np.all(arr[:,1]!=99.9) and np.all((arr[:,2]>=0)&(arr[:,2]<=100))
    return arr, {'archivo':names[0], 'sha256':hashlib.sha256(raw).hexdigest(),'estacion':rows[0][1],'horas':len(arr),'temperatura_min_media_max_C':[float(arr[:,1].min()),float(arr[:,1].mean()),float(arr[:,1].max())],'humedad_min_media_max_pct':[float(arr[:,2].min()),float(arr[:,2].mean()),float(arr[:,2].max())],'ausentes_temperatura_humedad':0}

def style():
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.labelsize':10,'xtick.labelsize':9,'ytick.labelsize':9,'legend.fontsize':9,'axes.spines.top':False,'axes.spines.right':False,'axes.grid':True,'axes.axisbelow':True,'grid.alpha':0.25,'grid.linewidth':0.5,'figure.dpi':150,'savefig.dpi':360})

def figures(blocks, weather, out):
    style(); out.mkdir(parents=True,exist_ok=True)
    x=np.arange(1,len(blocks)+1); blocks=np.asarray(blocks)
    fig,ax=plt.subplots(figsize=(6.2,3.15),layout='constrained'); ax.fill_between(x,blocks[:,0],blocks[:,2],alpha=.16,label='Mínimo–máximo'); ax.plot(x,blocks[:,1],lw=1.5,label='Media de 120 h'); ax.set(xlabel='Bloque consecutivo de 120 h',ylabel='Utilización normalizada (0–1)',xlim=(1,73),ylim=(0,1)); ax.set_xticks([1,13,25,37,49,61,73]); ax.legend(loc='lower right',frameon=False); fig.savefig(out/'Figura_Earth.png',bbox_inches='tight'); plt.close(fig)
    mons=np.arange(1,13); labels=['Ene','Feb','Mar','Abr','May','Jun','Jul','Ago','Sep','Oct','Nov','Dic']
    for j, name, ylabel, lim in [(1,'Figura_Temperatura_EPW.png','Temperatura exterior media (°C)',(20,32)),(2,'Figura_Humedad_EPW.png','Humedad relativa media (%)',(55,100))]:
        fig,ax=plt.subplots(figsize=(6.2,3.15),layout='constrained')
        for city, a in weather.items():
            y=[np.mean(a[a[:,0]==m,j]) for m in mons]; ax.plot(mons,y,marker='o',markersize=3.8,lw=1.5,label=city,linestyle='-' if city=='Singapur' else '--')
        ax.set(xlabel='Mes del año meteorológico típico',ylabel=ylabel,xlim=(1,12),ylim=lim); ax.set_xticks(mons,labels); ax.legend(loc='best',frameon=False); fig.savefig(out/name,bbox_inches='tight'); plt.close(fig)

def main():
    p=argparse.ArgumentParser(); p.add_argument('--earth',type=Path,required=True);p.add_argument('--singapur',type=Path,required=True);p.add_argument('--guayaquil',type=Path,required=True);p.add_argument('--out',type=Path,default=Path('resultados'));a=p.parse_args()
    b=a.earth.read_bytes(); assert hashlib.sha256(b).hexdigest()==EARTH_SHA, 'Earth distinto al auditado'
    values=np.loadtxt(io.BytesIO(b)); assert values.shape==(8760,) and np.isfinite(values).all() and np.all((values>=0)&(values<=1))
    w=values.reshape(73,120); blocks=np.column_stack((w.min(1),w.mean(1),w.max(1)))
    d=values.reshape(365,24); e={'filas':len(values),'min':float(values.min()),'media':float(values.mean()),'max':float(values.max()),'desv_est_poblacional':float(values.std()),'fuera_de_0_1':0,'bloques_24h_distintos':int(len(np.unique(d,axis=0))),'sha256':EARTH_SHA}
    s,sm=epw(a.singapur,'Singapur'); g,gm=epw(a.guayaquil,'Guayaquil'); weather={'Singapur':s,'Guayaquil':g}; figures(blocks,weather,a.out)
    np.savetxt(a.out/'Earth_bloques_120h.csv',np.column_stack((np.arange(1,74),blocks)),fmt=['%d','%.6f','%.6f','%.6f'],delimiter=',',header='bloque,minimo,media,maximo',comments='')
    with (a.out/'EPW_resumen_mensual.csv').open('w',newline='',encoding='utf-8') as f:
        writer=csv.writer(f);writer.writerow(['estacion','mes','horas','temperatura_media_C','humedad_relativa_media_pct']);
        for city,arr in weather.items():
            for month in range(1,13):
                m=arr[arr[:,0]==month];writer.writerow([city,month,len(m),round(float(m[:,1].mean()),6),round(float(m[:,2].mean()),6)])
    (a.out/'resumen.json').write_text(json.dumps({'Earth':e,'Singapur':sm,'Guayaquil':gm},ensure_ascii=False,indent=2),encoding='utf-8')
if __name__=='__main__': main()
