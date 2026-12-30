import json, sqlite3, shutil
from datetime import datetime
from pathlib import Path
import pandas as pd
import streamlit as st
from fdss_engine import load_rules, evaluate_applicant, evaluate_dataframe

st.set_page_config(page_title="SPK FDSS KIP Kuliah", page_icon="🎓", layout="wide")
ROOT=Path(__file__).parent
DB=ROOT/"kip_unived.db"
CFG=ROOT/"rules_config.json"
BACKUP=ROOT/"05_SISTEM_UPDATE_AMAN"
BACKUP.mkdir(exist_ok=True)

def db_conn():
    c=sqlite3.connect(DB,timeout=30,check_same_thread=False)
    c.execute("PRAGMA journal_mode=WAL;")
    c.execute("PRAGMA synchronous=NORMAL;")
    return c

def init_db():
    with db_conn() as c:
        c.execute("CREATE TABLE IF NOT EXISTS calon_pendaftar (no_pendaftaran TEXT PRIMARY KEY,nama_siswa TEXT NOT NULL,nik TEXT,prodi TEXT,aktif_dtsen TEXT,desil_dtsen TEXT,no_kip TEXT,no_kks TEXT,pekerjaan_ayah TEXT,pekerjaan_ibu TEXT,penghasilan_ayah TEXT,penghasilan_ibu TEXT,kepemilikan_rumah TEXT,sumber_listrik TEXT,luas_tanah TEXT,luas_bangunan TEXT,sumber_air TEXT,mck TEXT,prestasi_siswa TEXT,jumlah_tanggungan TEXT,jarak_pusat_kota REAL,updated_at TEXT)")
        c.execute("CREATE TABLE IF NOT EXISTS hasil_evaluasi_fdss (no_pendaftaran TEXT PRIMARY KEY,skor_pakar REAL,indeks_fuzzy REAL,kategori_keputusan TEXT,flag_gugur INTEGER,peringkat INTEGER,keterangan TEXT,evaluated_at TEXT)")
        c.execute("CREATE TABLE IF NOT EXISTS calon_penerima (no_pendaftaran TEXT PRIMARY KEY,nama_siswa TEXT,indeks_fuzzy REAL,status_verifikasi TEXT,updated_at TEXT)")
        c.execute("CREATE TABLE IF NOT EXISTS penetapan_final (no_pendaftaran TEXT PRIMARY KEY,nama_siswa TEXT,indeks_fuzzy REAL,status_penetapan TEXT,tanggal_penetapan TEXT)")
        c.execute("CREATE TABLE IF NOT EXISTS audit_trail (id INTEGER PRIMARY KEY AUTOINCREMENT,aksi TEXT,detail TEXT,waktu TEXT)")

def audit(action,detail):
    with db_conn() as c: c.execute("INSERT INTO audit_trail(aksi,detail,waktu) VALUES(?,?,?)",(action,detail,datetime.now().isoformat(timespec="seconds")))

def load_cfg(): return load_rules(str(CFG))
def read_all():
    with db_conn() as c: return pd.read_sql_query("SELECT * FROM calon_pendaftar",c)
def map_row(r):
    return {"Nama Siswa":r["nama_siswa"],"NIK":r["nik"],"Prodi":r["prodi"],"Aktif DTSEN":r["aktif_dtsen"],"Desil DTSEN":r["desil_dtsen"],"No. KIP":r["no_kip"],"No. KKS":r["no_kks"],"Pekerjaan Ayah":r["pekerjaan_ayah"],"Pekerjaan Ibu":r["pekerjaan_ibu"],"Penghasilan Ayah":r["penghasilan_ayah"],"Penghasilan Ibu":r["penghasilan_ibu"],"Kepemilikan Rumah":r["kepemilikan_rumah"],"Sumber Listrik":r["sumber_listrik"],"Luas Tanah":r["luas_tanah"],"Luas Bangunan":r["luas_bangunan"],"Sumber Air":r["sumber_air"],"MCK":r["mck"],"Prestasi Siswa":r["prestasi_siswa"],"Jumlah Tanggungan":r["jumlah_tanggungan"],"Jarak Pusat Kota (KM)":r["jarak_pusat_kota"]}

def sync_evaluations():
    raw=read_all()
    if raw.empty: return pd.DataFrame()
    data=pd.DataFrame([map_row(r) for _,r in raw.iterrows()])
    result,_=evaluate_dataframe(data,load_cfg())
    result.insert(0,"No_Pendaftaran",raw["no_pendaftaran"].values)
    with db_conn() as c:
        for _,r in result.iterrows():
            c.execute("INSERT OR REPLACE INTO hasil_evaluasi_fdss VALUES(?,?,?,?,?,?,?,?)",(str(r.No_Pendaftaran),float(r.Skor_Pakar),float(r.Indeks_Fuzzy),str(r.Kategori_FDSS),int(bool(r.Flag_Gugur)),int(r.Peringkat),str(r.Keterangan_Pakar),datetime.now().isoformat(timespec="seconds")))
    return result

init_db(); cfg=load_cfg()
st.title("🎓 Sistem Pendukung Keputusan KIP Kuliah")
st.caption("Universitas Lembah Dempo | Fuzzy Decision Support System")
portal=st.sidebar.radio("Pilih Portal",["Publik & Transparansi","Calon Pendaftar","Operator Kemahasiswaan","Administrator"])

if portal=="Publik & Transparansi":
    st.header("Portal Publik & Transparansi")
    with db_conn() as c:
        p=pd.read_sql_query("SELECT p.no_pendaftaran,p.nama_siswa,p.prodi,e.indeks_fuzzy,e.kategori_keputusan,e.flag_gugur,e.peringkat FROM calon_pendaftar p LEFT JOIN hasil_evaluasi_fdss e USING(no_pendaftaran)",c)
    a,b,d=st.columns(3); a.metric("Total Pendaftar",len(p)); b.metric("Memenuhi Syarat",int((p.flag_gugur==0).sum()) if not p.empty else 0); d.metric("Gugur Administratif",int((p.flag_gugur==1).sum()) if not p.empty else 0)
    if not p.empty:
        st.bar_chart(p["kategori_keputusan"].fillna("Belum dievaluasi").value_counts())
    no=st.text_input("Cari status menggunakan No. Pendaftaran")
    if st.button("Cari Status"):
        if not no: st.warning("Masukkan nomor pendaftaran.")
        else:
            found=p[p.no_pendaftaran.astype(str)==no.strip()]
            if found.empty: st.error("Nomor pendaftaran tidak ditemukan.")
            else:
                r=found.iloc[0]; st.success(f"{r.nama_siswa} — {r.kategori_keputusan or 'Belum dievaluasi'}")
                st.write("Indeks FDSS:",r.indeks_fuzzy,"| Peringkat:",r.peringkat)
                st.caption("NIK tidak ditampilkan untuk menjaga privasi.")
    st.dataframe(p.drop(columns=["flag_gugur"],errors="ignore"),use_container_width=True,hide_index=True)

elif portal=="Calon Pendaftar":
    st.header("Portal Calon Pendaftar")
    with st.form("register"):
        no=st.text_input("Nomor pendaftaran *"); nama=st.text_input("Nama lengkap *"); nik=st.text_input("NIK (disimpan terbatas)"); prodi=st.text_input("Program studi")
        c1,c2=st.columns(2)
        with c1:
            aktif=st.selectbox("Status DTSEN",["Aktif","Tidak Aktif"]); desil=st.selectbox("Desil DTSEN",["1","2","3","4","5","6","7","8","9","10"])
            kip=st.text_input("Nomor KIP (jika ada)"); kks=st.text_input("Nomor KKS (jika ada)")
            pa=st.text_input("Pekerjaan Ayah"); pi=st.text_input("Pekerjaan Ibu")
            ga=st.text_input("Penghasilan Ayah",placeholder="Contoh: Kurang dari Rp1.000.000"); gi=st.text_input("Penghasilan Ibu")
        with c2:
            rumah=st.text_input("Kepemilikan rumah"); listrik=st.text_input("Sumber listrik"); tanah=st.text_input("Luas tanah"); bangunan=st.text_input("Luas bangunan"); air=st.text_input("Sumber air"); mck=st.text_input("MCK")
            prestasi=st.text_input("Prestasi siswa"); tanggungan=st.text_input("Jumlah tanggungan",value="3"); jarak=st.number_input("Jarak pusat kota (KM)",1.0,60.0,15.0)
        submit=st.form_submit_button("Simpan dan Hitung FDSS")
    if submit:
        if not no.strip() or not nama.strip(): st.error("Nomor pendaftaran dan nama wajib diisi.")
        else:
            vals=(no.strip(),nama.strip(),nik,prodi,aktif,desil,kip,kks,pa,pi,ga,gi,rumah,listrik,tanah,bangunan,air,mck,prestasi,tanggungan,float(jarak),datetime.now().isoformat(timespec="seconds"))
            with db_conn() as c: c.execute("INSERT OR REPLACE INTO calon_pendaftar VALUES("+",".join(["?"]*22)+")",vals)
            audit("Pendaftaran/perubahan profil",no)
            result=evaluate_applicant(map_row(dict(zip(["no_pendaftaran","nama_siswa","nik","prodi","aktif_dtsen","desil_dtsen","no_kip","no_kks","pekerjaan_ayah","pekerjaan_ibu","penghasilan_ayah","penghasilan_ibu","kepemilikan_rumah","sumber_listrik","luas_tanah","luas_bangunan","sumber_air","mck","prestasi_siswa","jumlah_tanggungan","jarak_pusat_kota","updated_at"],vals))),cfg)
            st.success("Data tersimpan dan dinilai."); st.metric("Indeks Fuzzy",result["Indeks_Fuzzy"]); st.write("Kategori:",result["Kategori_FDSS"])

elif portal=="Operator Kemahasiswaan":
    st.header("Portal Operator Kemahasiswaan")
    st.subheader("Impor data hasil/pendaftar dari Google Colab")
    uploaded=st.file_uploader("Unggah CSV atau Excel hasil dataset Colab", type=["csv","xlsx"], key="import_dataset")
    if uploaded is not None and st.button("Impor data ke SQLite", key="do_import"):
        try:
            incoming=pd.read_csv(uploaded) if uploaded.name.lower().endswith(".csv") else pd.read_excel(uploaded)
            # Terima nama kolom dataset notebook; simpan kolom yang tersedia ke skema aplikasi.
            aliases={"No_Pendaftaran":"no_pendaftaran","Nama Siswa":"nama_siswa","NIK":"nik","Prodi":"prodi","Aktif DTSEN":"aktif_dtsen","Desil DTSEN":"desil_dtsen","No. KIP":"no_kip","No. KKS":"no_kks","Pekerjaan Ayah":"pekerjaan_ayah","Pekerjaan Ibu":"pekerjaan_ibu","Penghasilan Ayah":"penghasilan_ayah","Penghasilan Ibu":"penghasilan_ibu","Kepemilikan Rumah":"kepemilikan_rumah","Sumber Listrik":"sumber_listrik","Luas Tanah":"luas_tanah","Luas Bangunan":"luas_bangunan","Sumber Air":"sumber_air","MCK":"mck","Prestasi Siswa":"prestasi_siswa","Jumlah Tanggungan":"jumlah_tanggungan","Jarak Pusat Kota (KM)":"jarak_pusat_kota"}
            incoming=incoming.rename(columns=aliases)
            required=["no_pendaftaran","nama_siswa"]
            if not all(col in incoming.columns for col in required):
                st.error("Dataset wajib memiliki kolom No_Pendaftaran dan Nama Siswa.")
            else:
                fields=["no_pendaftaran","nama_siswa","nik","prodi","aktif_dtsen","desil_dtsen","no_kip","no_kks","pekerjaan_ayah","pekerjaan_ibu","penghasilan_ayah","penghasilan_ibu","kepemilikan_rumah","sumber_listrik","luas_tanah","luas_bangunan","sumber_air","mck","prestasi_siswa","jumlah_tanggungan","jarak_pusat_kota"]
                for col in fields:
                    if col not in incoming.columns: incoming[col]="Tidak Diketahui"
                incoming["updated_at"]=datetime.now().isoformat(timespec="seconds")
                with db_conn() as c:
                    incoming[fields+["updated_at"]].to_sql("_import_tmp",c,if_exists="replace",index=False)
                    c.execute("INSERT OR REPLACE INTO calon_pendaftar SELECT * FROM _import_tmp")
                    c.execute("DROP TABLE _import_tmp")
                audit("Impor dataset Colab",f"{len(incoming)} baris")
                st.success(f"Berhasil mengimpor {len(incoming)} baris. Tekan Batch Re-Evaluation setelah impor.")
        except Exception as exc:
            st.error(f"Impor gagal: {exc}")
    df=sync_evaluations()
    if df.empty: st.info("Belum ada pendaftar.")
    else:
        st.dataframe(df,use_container_width=True,hide_index=True)
        threshold=st.slider("Simulasi ambang kelayakan",0.0,1.0,float(cfg["fuzzy_membership"]["layak_min"]),0.01)
        st.metric("Jumlah kandidat pada/di atas ambang",int(((df.Indeks_Fuzzy>=threshold)&(~df.Flag_Gugur)).sum()))
        pilihan=st.selectbox("Nomor pendaftaran untuk nominasi",df.loc[~df.Flag_Gugur,"No_Pendaftaran"].astype(str).tolist() or [""])
        if st.button("Ekspor nominasi ke calon_penerima") and pilihan:
            row=df[df.No_Pendaftaran.astype(str)==pilihan].iloc[0]
            with db_conn() as c: c.execute("INSERT OR REPLACE INTO calon_penerima VALUES(?,?,?,?,?)",(pilihan,str(row.get("Nama Siswa","")),float(row.Indeks_Fuzzy),"Menunggu Verifikasi",datetime.now().isoformat(timespec="seconds")))
            audit("Nominasi operator",pilihan); st.success("Nominasi disimpan.")
        with db_conn() as c: nom=pd.read_sql_query("SELECT * FROM calon_penerima",c)
        st.subheader("Daftar nominasi"); st.dataframe(nom,use_container_width=True,hide_index=True)

else:
    st.header("Portal Administrator Utama")
    st.warning("Batasi akses portal ini kepada administrator saat aplikasi dipublikasikan. Aktifkan autentikasi Streamlit/secrets sebelum penggunaan data nyata.")
    cfg=load_cfg(); st.json(cfg)
    with st.form("rules"):
        st.subheader("Editor ambang kategori")
        s=st.slider("Sangat layak minimum",0.0,1.0,float(cfg["fuzzy_membership"]["sangat_layak_min"]),0.01)
        l=st.slider("Layak minimum",0.0,1.0,float(cfg["fuzzy_membership"]["layak_min"]),0.01)
        d=st.slider("Dipertimbangkan minimum",0.0,1.0,float(cfg["fuzzy_membership"]["dipertimbangkan_min"]),0.01)
        save=st.form_submit_button("Simpan aturan dan backup")
    if save:
        backup=BACKUP/("rules_config_"+datetime.now().strftime("%Y%m%d_%H%M%S")+".json"); shutil.copy2(CFG,backup)
        cfg["fuzzy_membership"]={"sangat_layak_min":s,"layak_min":l,"dipertimbangkan_min":d}; cfg["last_updated"]=datetime.now().isoformat(timespec="seconds")
        CFG.write_text(json.dumps(cfg,indent=2,ensure_ascii=False),encoding="utf-8")
        audit("Perubahan aturan",json.dumps(cfg["fuzzy_membership"])); st.success("Aturan disimpan. Jalankan Batch Re-Evaluation.")
    if st.button("Batch Re-Evaluation"):
        updated=sync_evaluations(); audit("Batch Re-Evaluation",f"{len(updated)} pendaftar dievaluasi ulang."); st.success(f"Evaluasi ulang selesai: {len(updated)} pendaftar.")
    with db_conn() as c: final=pd.read_sql_query("SELECT * FROM penetapan_final",c)
    st.subheader("Penerbitan penetapan final / SK")
    with st.form("sk"):
        no_sk=st.text_input("No. pendaftaran"); status_sk=st.selectbox("Status penetapan",["Ditetapkan sebagai penerima","Cadangan","Tidak ditetapkan"]); issue=st.form_submit_button("Simpan penetapan")
    if issue and no_sk:
        with db_conn() as c:
            r=c.execute("SELECT nama_siswa FROM calon_pendaftar WHERE no_pendaftaran=?",(no_sk,)).fetchone()
            e=c.execute("SELECT indeks_fuzzy FROM hasil_evaluasi_fdss WHERE no_pendaftaran=?",(no_sk,)).fetchone()
            if r:
                c.execute("INSERT OR REPLACE INTO penetapan_final VALUES(?,?,?,?,?)",(no_sk,r[0],e[0] if e else 0,status_sk,datetime.now().isoformat(timespec="seconds")))
                audit("Penerbitan SK",no_sk); st.success("Penetapan tersimpan.")
            else: st.error("Nomor pendaftaran tidak ditemukan.")
    with db_conn() as c: st.dataframe(pd.read_sql_query("SELECT * FROM audit_trail ORDER BY id DESC",c),use_container_width=True,hide_index=True)
