# Klasifikasi Emosi pada Ulasan Produk Berbahasa Indonesia

Bandingkan prediksi dua model IndoBERT untuk lima emosi dalam ulasan produk berbahasa Indonesia.

“Takut barangnya rusak di jalan” dan “Kecewa, barangnya sampai dalam keadaan rusak” sama-sama mengungkapkan sentimen negatif. Ulasan pertama menunjukkan kekhawatiran, sedangkan ulasan kedua menunjukkan kekecewaan.

Proyek ini menguji kemampuan IndoBERT Large dalam membedakan lima emosi pembeli, yaitu Anger, Fear, Happy, Love, dan Sadness. Data penelitian berasal dari [PRDECT-ID](https://data.mendeley.com/datasets/574v66hf2v/1), yang berisi 5.400 ulasan Tokopedia dari 29 kategori produk.

Demo membandingkan dua model. **IndoBERT Baseline** menggunakan IndoBERT Large yang dilatih langsung untuk mengenali lima emosi dari ulasan berlabel. **DAPT + MTL** lebih dulu mempelajari bahasa yang digunakan dalam ulasan produk, lalu belajar memprediksi emosi dan sentimen secara bersamaan.

## Cara mencoba demo

[Buka demo di Streamlit](https://ecommercereviewemotion.streamlit.app/)

Di panel **Settings**, pilih **Language / Bahasa** untuk beralih antara English dan Bahasa Indonesia. Hasil prediksi tetap tersedia saat bahasa berubah. Gunakan ulasan berbahasa Indonesia untuk kedua pilihan bahasa.

1. Pilih **Single review**, masukkan ulasan, lalu klik **Predict emotion**.
2. Lihat emosi yang dipilih model dan probabilitas untuk setiap emosi di bagian **Analysis results**.
3. Untuk membandingkan hasilnya, centang **Compare both models** di bagian **Settings**, lalu jalankan prediksi lagi.

Untuk mencoba banyak ulasan sekaligus, buka **Product link** dan klik **Try 15 sample reviews**. Kamu juga bisa menempelkan satu ulasan per baris atau mengunggah CSV. Hasilnya bisa difilter berdasarkan emosi dan diunduh sebagai CSV.

Di **Product link**, tempel tautan Tokopedia atau Shopee Indonesia, lalu klik **Fetch and analyze**. Kamu juga bisa menempelkan pesan berisi satu tautan pendek. Setiap klik meminta ulasan langsung dari marketplace. Hasil hanya mencakup ulasan unik yang terbaca di halaman publik pertama, sesuai batas yang kamu pilih.

Jika halaman meminta login, membutuhkan JavaScript, atau tidak merespons, analisis otomatis bisa gagal. Demo tidak mengganti ulasan yang gagal dimuat dengan data contoh. Untuk menganalisis secara manual, buka halaman produk, tempel satu ulasan per baris, lalu pilih **Analyze pasted reviews**.
