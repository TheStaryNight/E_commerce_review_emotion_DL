# Emosi dalam ulasan produk

Coba 15 ulasan contoh atau masukkan ulasan berbahasa Indonesia. Aplikasi memprediksi satu dari lima emosi, yaitu Anger, Fear, Happy, Love atau Sadness.

Pilih **Bandingkan kedua model** untuk melihat hasil Kontrol dan DAPT + MTL. Keduanya menggunakan IndoBERT Large dengan seed 128 pada pembagian data berdasarkan produk. DAPT + MTL juga memprediksi sentimen positif atau negatif.

Demo ini memakai model tunggal per konfigurasi. Hasilnya bisa berbeda dari hasil ensemble pada presentasi. Gunakan prediksi untuk eksplorasi dan periksa kembali ulasan yang ambigu.

Tautan Tokopedia dan Shopee hanya bisa dibaca jika halaman publik memuat teks ulasan. Jika ulasan tidak tersedia, gunakan teks atau CSV. Hindari memasukkan data pribadi.

Data penelitian berasal dari [PRDECT-ID](https://data.mendeley.com/datasets/574v66hf2v/1). Model dasarnya adalah [IndoBERT Large](https://huggingface.co/indobenchmark/indobert-large-p2). Contoh bawaan merupakan teks buatan.

## Menjalankan aplikasi

Di Linux x86_64, gunakan Python 3.12 dan pasang dependensi dengan `pip install -r requirements.txt`. Jalankan `streamlit run app.py` dari direktori ini.

Untuk inferensi, siapkan variabel `MODEL_DIR` yang mengarah ke folder model dan tokenizer di komputer, atau atur `HF_REPO_ID` dan `HF_TOKEN` di Streamlit Secrets. Token hanya memerlukan izin baca pada repositori model. Aplikasi memuat satu model pada satu waktu untuk menghemat RAM. Pemuatan awal bisa lebih lama karena aplikasi perlu mengunduh bobot.
