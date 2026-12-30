"""Mesin penilaian FDSS KIP Kuliah. Aturan dapat diubah melalui rules_config.json."""
import json, re
from datetime import datetime
import numpy as np
import pandas as pd

TEXT_MISSING = "Tidak Diketahui"

def load_rules(path="rules_config.json"):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)

def clean_data(df):
    out = df.copy()
    missing_before = int(out.isna().sum().sum())
    for col in out.columns:
        if pd.api.types.is_object_dtype(out[col]) or pd.api.types.is_string_dtype(out[col]):
            out[col] = out[col].map(lambda x: re.sub(r"\s+", " ", x.strip()) if isinstance(x, str) else x)
            out[col] = out[col].fillna(TEXT_MISSING)
    return out, {"missing_cells_before": missing_before, "rows_preserved": len(out)}

def _txt(row, key):
    v = row.get(key, TEXT_MISSING)
    return "" if pd.isna(v) else str(v).strip().lower()

def _number(v, default=0.0):
    m = re.search(r"-?\d+(?:[.,]\d+)?", str(v))
    return float(m.group().replace(",", ".")) if m else default

def _trapmf(x, a, b, c, d):
    if x < a or x > d: return 0.0
    if b <= x <= c: return 1.0
    if a <= x < b: return 1.0 if a == b else (x-a)/(b-a)
    return 1.0 if c == d else (d-x)/(d-c)

def _trimf(x, a, b, c):
    if x <= a or x >= c: return 0.0
    if x == b: return 1.0
    return (x-a)/(b-a) if x < b else (c-x)/(c-b)

def _centroid(dims, cfg):
    # Empat dimensi dinormalisasi [0,1], lalu diagregasi dengan aturan fuzzy Mamdani.
    strength = float(np.mean(dims))
    x = np.arange(0.0, 1.0001, float(cfg.get("fuzzy_output", {}).get("step", 0.005)))
    low = np.array([_trapmf(v, 0.0, 0.0, 0.25, 0.50) for v in x])
    mid = np.array([_trimf(v, 0.25, 0.55, 0.80) for v in x])
    high = np.array([_trapmf(v, 0.60, 0.80, 1.0, 1.0) for v in x])
    agg = np.maximum.reduce([np.minimum(1-strength, low), np.minimum(strength, mid), np.minimum(strength, high)])
    area = np.trapezoid(agg, x)
    return float(np.trapezoid(x * agg, x) / area) if area > 0 else 0.0

def evaluate_applicant(row, cfg):
    bk, bu = cfg["bobot_khusus"], cfg["bobot_prioritas_umum"]
    detail, reasons = {}, []
    desil_match = re.search(r"\d+", _txt(row, "Desil DTSEN"))
    desil = int(desil_match.group()) if desil_match else 0
    gugur = desil >= 5
    if gugur: reasons.append(f"Desil {desil}: gugur administratif")
    active = 1.0 if "aktif" in _txt(row,"Aktif DTSEN") and "tidak aktif" not in _txt(row,"Aktif DTSEN") else 0.0
    admin = (active + (1.0 if desil in (1,2) else 0.7 if desil == 3 else 0.3 if desil == 4 else 0.0)) / 2
    kip = 1.0 if _txt(row,"No. KIP") not in ("", "-", "0", "tidak diketahui", "tidak ada") else 0.0
    kks = 1.0 if _txt(row,"No. KKS") not in ("", "-", "0", "tidak diketahui", "tidak ada") else 0.0
    income = 0.0
    for key in ("Penghasilan Ayah", "Penghasilan Ibu"):
        val = _txt(row,key)
        income += 1.0 if ("tidak berpenghasilan" in val or "kurang" in val or "<" in val) else 0.7 if "1.000.000" in val else 0.4 if "2.500" in val else 0.2
    income /= 2
    jobs = sum(1.0 if any(w in _txt(row,k) for w in ("tidak bekerja","buruh","harian","ibu rumah tangga")) else 0.5 for k in ("Pekerjaan Ayah","Pekerjaan Ibu"))/2
    ekonomi = min(1.0, (income*0.7 + jobs*0.3)*0.8 + (kip+kks)*0.1)
    housing_keys = ["Kepemilikan Rumah","Sumber Listrik","Luas Tanah","Luas Bangunan","Sumber Air","MCK"]
    housing_scores=[]
    for key in housing_keys:
        val=_txt(row,key)
        housing_scores.append(1.0 if any(w in val for w in ("menumpang","bebas sewa","tidak ada","berbagi","sungai","hujan","tidak memiliki","darurat")) else 0.65 if any(w in val for w in ("kontrak","sewa","sumur gali","diluar","sempit")) else 0.3)
    hunian=float(np.mean(housing_scores))
    tanggungan=min(_number(row.get("Jumlah Tanggungan",0))/6,1.0)
    prestasi=_txt(row,"Prestasi Siswa")
    prestasi_score=0.9 if "nasional" in prestasi else 0.7 if "provinsi" in prestasi or "provensi" in prestasi else 0.5 if "kabupaten" in prestasi or "kota" in prestasi else 0.25
    jarak=_number(row.get("Jarak Pusat Kota (KM)", 15),15)
    jarak_score=1.0 if jarak>30 else 0.8 if jarak>=21 else 0.6 if jarak>=11 else 0.4 if jarak>=5 else 0.2
    beban=(tanggungan+prestasi_score+jarak_score)/3
    dims=[admin,ekonomi,hunian,beban]
    indeks=0.0 if gugur else _centroid(dims,cfg)
    fm=cfg["fuzzy_membership"]
    kategori="GUGUR ADMINISTRATIF" if gugur else "SANGAT LAYAK" if indeks>=fm["sangat_layak_min"] else "LAYAK" if indeks>=fm["layak_min"] else "DIPERTIMBANGKAN" if indeks>=fm["dipertimbangkan_min"] else "KURANG LAYAK"
    skor_pakar=round(100*float(np.mean(dims)),2)
    detail.update({"C1_Admin_Desil":round(admin,3),"C2_Ekonomi":round(ekonomi,3),"C3_Hunian":round(hunian,3),"C4_Beban_Prestasi_Jarak":round(beban,3),"Jarak_KM":jarak})
    return {"Skor_Pakar":skor_pakar,"Indeks_Fuzzy":round(indeks,4),"Kategori_FDSS":kategori,"Flag_Gugur":bool(gugur),"Keterangan_Pakar":"; ".join(reasons) if reasons else "Memenuhi syarat administratif","Rincian_JSON":json.dumps(detail,ensure_ascii=False)}

def evaluate_dataframe(df, cfg):
    clean, profiling=clean_data(df)
    results=pd.DataFrame([evaluate_applicant(r,cfg) for _,r in clean.iterrows()],index=clean.index)
    out=pd.concat([clean,results],axis=1)
    valid=~out["Flag_Gugur"]
    out["Peringkat"]=0
    out.loc[valid,"Peringkat"]=out.loc[valid,"Indeks_Fuzzy"].rank(ascending=False,method="min").astype(int)
    out=out.sort_values(["Flag_Gugur","Peringkat","Skor_Pakar"],ascending=[True,True,False]).reset_index(drop=True)
    return out,profiling
