# Klasifikasi Emosi pada Ulasan Produk Berbahasa Indonesia

Bandingkan prediksi dua model IndoBERT untuk lima emosi dalam ulasan produk berbahasa Indonesia.

“Takut barangnya rusak di jalan” dan “Kecewa, barangnya sampai dalam keadaan rusak” sama-sama mengungkapkan sentimen negatif. Ulasan pertama menunjukkan kekhawatiran, sedangkan ulasan kedua menunjukkan kekecewaan.

Proyek ini menguji kemampuan IndoBERT Large dalam membedakan lima emosi pembeli, yaitu Anger, Fear, Happy, Love, dan Sadness. Data penelitian berasal dari [PRDECT-ID](https://data.mendeley.com/datasets/574v66hf2v/1), yang berisi 5.400 ulasan Tokopedia dari 29 kategori produk.

Demo membandingkan dua model. **IndoBERT Baseline** menggunakan IndoBERT Large yang dilatih langsung untuk mengenali lima emosi dari ulasan berlabel. **DAPT + MTL** lebih dulu mempelajari bahasa yang digunakan dalam ulasan produk, lalu belajar memprediksi emosi dan sentimen secara bersamaan.

## Cara mencoba demo

[Buka demo di Streamlit](https://ecommercereviewemotion.streamlit.app/)

1. Pilih **Coba satu kalimat**, masukkan ulasan, lalu klik **Prediksi emosi**.
2. Lihat emosi yang dipilih model dan probabilitas untuk setiap emosi di bagian **Hasil analisis**.
3. Untuk membandingkan hasilnya, centang **Bandingkan kedua model** di bagian **Pengaturan**, lalu jalankan prediksi lagi.

Untuk mencoba banyak ulasan sekaligus, buka **Link produk** dan klik **Coba dengan 15 contoh ulasan**. Kamu juga bisa menempelkan satu ulasan per baris atau mengunggah CSV. Hasilnya bisa difilter berdasarkan emosi dan diunduh sebagai CSV.

Di **Link produk**, tempel tautan Tokopedia atau Shopee Indonesia, lalu klik **Ambil dan analisis**. Kamu juga bisa menempelkan pesan berisi satu tautan pendek. Setiap klik meminta ulasan langsung dari marketplace. Hasil hanya mencakup ulasan unik yang terbaca di halaman publik pertama, sesuai batas yang kamu pilih.

Jika halaman meminta login, membutuhkan JavaScript, atau tidak merespons, analisis otomatis bisa gagal. Demo tidak mengganti ulasan yang gagal dimuat dengan data contoh. Untuk menganalisis secara manual, buka halaman produk, tempel satu ulasan per baris, lalu pilih **Analisis ulasan yang ditempel**.
