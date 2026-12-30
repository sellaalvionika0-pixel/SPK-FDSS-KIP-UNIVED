# SPK FDSS KIP Kuliah – Universitas Lembah Dempo

Aplikasi demonstrasi Sistem Pendukung Keputusan KIP Kuliah dengan empat portal: Publik, Calon Pendaftar, Operator Kemahasiswaan, dan Administrator.

## Struktur
- `app.py`: aplikasi multi-portal Streamlit.
- `fdss_engine.py`: pembersihan data, penilaian empat dimensi, inferensi fuzzy dan defuzzifikasi centroid.
- `rules_config.json`: konfigurasi bobot dan ambang keputusan.
- `requirements.txt`: dependensi aplikasi.
- `UAS_Capstone_FDSS_KIP_Unived_NIM_NAMA.ipynb`: notebook Colab utama (letakkan salinan notebook UAS final di sini).
- `Laporan_Evaluasi_Rekomendasi_UAS.pdf`: laporan evaluasi final (letakkan PDF final di sini).

## Menjalankan lokal
```bash
pip install -r requirements.txt
streamlit run app.py
```

## Deploy ke Streamlit Community Cloud
1. Unggah seluruh file ke repository GitHub.
2. Buka https://share.streamlit.io/ dan login dengan GitHub.
3. Pilih repository, branch `main`, dan main file `app.py`.
4. Deploy. Salin URL aplikasi ke bagian ini setelah deployment berhasil.

**Link aplikasi Streamlit:** _isi setelah deploy_.

## Catatan penting
Aplikasi ini merupakan kerangka implementasi akademik. Sebelum menggunakan data pribadi sungguhan, wajib aktifkan autentikasi dan pengaturan rahasia, batasi akses portal operator/admin, serta gunakan penyimpanan database terkelola yang persisten. Penyimpanan SQLite pada filesystem Streamlit Community Cloud tidak dijamin permanen setelah restart/redeploy. Lakukan uji kesesuaian hasil terhadap dataset dan aturan resmi kampus sebelum dijadikan keputusan seleksi.
