import os
from pathlib import Path

cache = Path(__file__).resolve().parent / '.cache'
cache.mkdir(exist_ok = True)
os.environ['HF_HUB_DISABLE_XET'] = '1'
os.environ['HF_HUB_DISABLE_TELEMETRY'] = '1'
os.environ['TOKENIZERS_PARALLELISM'] = 'false'
os.environ['MPLCONFIGDIR'] = str(cache)

import altair as alt
import pandas as pd
import streamlit as st

from model import LABELS, NAMES, predict
from scraper import ReviewsUnavailable, ScraperError, fetch_reviews
from utils import COLORS, clean, export_csv, read_csv, results


st.set_page_config(page_title="Emosi dalam ulasan produk", layout="wide")

sample = Path(__file__).with_name('sample_reviews.csv').read_bytes()
palette = alt.Scale(domain = list(LABELS), range = [COLORS[k] for k in LABELS])
read_public = st.cache_data(ttl = 300, max_entries = 20, show_spinner = False)(fetch_reviews)


def analyze(items, origin):
    texts = clean(items, limit)
    if not texts:
        st.warning('Masukkan minimal satu ulasan yang berisi teks.')
        return

    progress = st.progress(0.0)
    output = {}
    try:
        for index, key in enumerate(arms):
            with st.spinner('Memuat dan menjalankan ' + NAMES[key] + '...'):
                def update(fraction):
                    progress.progress((index + fraction) / len(arms))

                scores, sentiment = predict(texts, key, update)
                output[key] = results(texts, scores, sentiment)
                update(1.0)

        st.session_state.analysis = (origin, output, settings)
        st.session_state.pop('emotion_filter', None)
        st.session_state.pop('diff_filter', None)

    except FileNotFoundError:
        st.error('Model belum tersedia. Coba lagi setelah aplikasi selesai dimuat.')
    except Exception as exc:
        st.error('Model gagal memproses ulasan. Periksa konfigurasi tokenizer, bobot, dan memori.')
        print('Kendala prediksi', type(exc).__name__, flush = True)
    finally:
        progress.empty()


def charts(frame):
    counts = frame.groupby('Emosi').size().reindex(LABELS, fill_value = 0)
    values = counts.rename('Jumlah').reset_index()
    values['Porsi'] = values.Jumlah / len(frame)
    values['Rata'] = frame.groupby('Emosi').Keyakinan.mean().reindex(LABELS).values
    single = len(frame) == 1

    if single:
        values['Rata'] = [frame.iloc[0]['P ' + name] * 100 for name in LABELS]

    color = alt.Color('Emosi:N', scale = palette, legend = None)
    base = alt.Chart(values)
    if not single:
        ring = base.mark_arc(innerRadius = 58, outerRadius = 91, stroke = 'white').encode(
            theta = 'Jumlah:Q',
            color = alt.Color('Emosi:N', scale = palette, legend = alt.Legend(orient = 'right', title = None)),
            tooltip = ['Emosi', 'Jumlah', alt.Tooltip('Porsi:Q', format = '.1%')]
        )
        areas = st.columns([1, 1.2]) if not compare else [st.container(), st.container()]
        areas[0].markdown('**Distribusi emosi**')
        areas[0].altair_chart(ring.properties(height = 210), width = 'stretch')

    target = st.container() if single else areas[1]
    target.markdown('**Probabilitas tiap emosi**' if single else '**Rata-rata keyakinan per prediksi emosi**')
    bars = base.encode(
        x = alt.X('Rata:Q', scale = alt.Scale(domain = [0, 100]), axis = alt.Axis(title = 'Persen')),
        y = alt.Y('Emosi:N', sort = list(LABELS), title = None),
        tooltip = ['Emosi', alt.Tooltip('Rata:Q', format = '.2f', title = 'Persen')]
    )
    bars = bars.mark_bar(size = 23, cornerRadiusEnd = 3).encode(color = color) + bars.mark_text(
        align = 'left', dx = 5, color = '#142C4A'
    ).encode(text = alt.Text('Rata:Q', format = '.1f'))
    target.altair_chart(bars.properties(height = 192).configure_view(strokeWidth = 0), width = 'stretch')


def emotion_color(label):
    return 'background-color: ' + COLORS[label] + '35'


def show_table(frame):
    columns = [k for k in frame if not k.startswith('P ')]
    view = frame[columns].copy()
    emotions = [k for k in columns if k in ['Emosi', 'Kontrol', 'DAPT + MTL']]
    styled = view.style.map(emotion_color, subset = emotions)
    settings = {'Ulasan': st.column_config.TextColumn('Ulasan', width = 'large')}

    for col in columns:
        if col.startswith('Keyakinan'):
            settings[col] = st.column_config.ProgressColumn(col, min_value = 0, max_value = 100, format = '%.1f%%')

    st.dataframe(styled, column_config = settings, hide_index = True, width = 'stretch')


def summary(frame):
    counts = frame.Emosi.value_counts()
    dominant = ', '.join(counts[counts == counts.max()].index)
    cols = st.columns(3 if 'Sentimen' in frame else 2)
    cols[0].metric('Ulasan unik', len(frame))
    cols[1].metric('Emosi dominan', dominant if len(dominant) < 14 else 'Seri')

    if len(dominant) >= 14:
        st.caption('Emosi dengan frekuensi tertinggi adalah ' + dominant + '.')

    if 'Sentimen' in frame:
        if len(frame) == 1:
            cols[2].metric('Sentimen', frame.Sentimen.iloc[0])
        else:
            cols[2].metric('Positif', f"{frame.Sentimen.eq('Positif').mean():.1%}")

    charts(frame)


with st.sidebar:
    st.header('Pengaturan')
    st.caption('Model perlu waktu untuk dimuat saat pertama kali digunakan.')
    selected = st.selectbox('Model', list(NAMES), format_func = NAMES.get)
    compare = st.checkbox('Bandingkan kedua model')
    limit = st.slider('Batas ulasan unik', 1, 100, 50)
    arms = ['kontrol', 'dapt_mtl'] if compare else [selected]
    settings = (tuple(arms), limit)

    st.divider()
    st.markdown('**IndoBERT Large**')
    st.caption('Split produk, seed 128. Model DAPT + MTL memakai bobot sentimen 0,2.')
    st.download_button('Unduh 15 contoh ulasan', sample, 'sample_reviews.csv', 'text/csv')
    if st.button('Bersihkan hasil'):
        st.session_state.pop('analysis', None)
        st.session_state.pop('missing_reviews', None)

st.title('Emosi dalam ulasan produk')
st.write('Kenali emosi pembeli dari ulasan berbahasa Indonesia dan periksa prediksi yang meragukan.')

a, b, c, d = st.tabs(['Link produk', 'Tempel ulasan', 'Unggah CSV', 'Coba satu kalimat'])

with a:
    with st.form('product'):
        url = st.text_input('Tautan produk Tokopedia atau Shopee', max_chars = 2048, placeholder = 'https://www.tokopedia.com/toko/produk')
        st.caption('Kami membaca ulasan yang tampil di halaman publik pertama. Jika ulasan tidak terbaca, kamu bisa menempelkannya di sini.')
        go = st.form_submit_button('Ambil dan analisis', type = 'primary')

    if go:
        st.session_state.pop('analysis', None)
        st.session_state.pop('missing_reviews', None)
        st.session_state.pop('copied_reviews', None)
        try:
            with st.spinner('Membaca halaman produk...'):
                site, product, items = read_public(url.strip(), limit)
            analyze(items, f'{site}, halaman pertama ({product})')
        except ReviewsUnavailable as exc:
            st.session_state.missing_reviews = (str(exc), exc.product_url)
        except ScraperError as exc:
            st.warning(str(exc))

    if 'missing_reviews' in st.session_state:
        message, product_url = st.session_state.missing_reviews
        st.info(message)
        if product_url:
            st.link_button('Buka halaman produk', product_url)

        with st.form('copied'):
            pasted = st.text_area('Salin ulasan pembeli lalu tempel di sini, satu per baris',
                                  key = 'copied_reviews', height = 120, max_chars = 400000)
            if st.form_submit_button('Analisis ulasan yang ditempel', type = 'primary'):
                st.session_state.pop('analysis', None)
                analyze(pasted.splitlines(), 'Ulasan yang ditempel manual')

    if st.button('Coba dengan 15 contoh ulasan'):
        st.session_state.pop('analysis', None)
        analyze(read_csv(sample).ulasan.tolist(), 'Contoh ulasan buatan')

with b:
    lines = st.text_area('Satu ulasan per baris', height = 145, max_chars = 400000, key = 'manual_reviews',
                         placeholder = 'Bahan lembut dan jahitannya rapi.\nKecewa, barang yang datang berbeda.')
    if st.button('Analisis ulasan', type = 'primary'):
        st.session_state.pop('analysis', None)
        analyze(lines.splitlines(), 'Teks manual')

with c:
    upload = st.file_uploader('CSV berformat UTF-8 dengan judul kolom', type = 'csv')
    if upload is not None:
        try:
            data = read_csv(upload.getvalue())
            col = st.selectbox('Kolom ulasan', data.columns.tolist())
            st.caption('Membaca maksimal 5.000 baris awal. Teks kosong dan duplikat akan dilewati.')
            if st.button('Analisis CSV', type = 'primary'):
                st.session_state.pop('analysis', None)
                analyze(data[col].tolist(), 'CSV')
        except (ValueError, UnicodeError, pd.errors.ParserError):
            st.warning('Periksa isi CSV, judul kolom, dan penyandian UTF-8.')

with d:
    with st.form('one'):
        sentence = st.text_input('Tulis satu ulasan', value = 'Dusnya robek dan kemasannya terbuka.', max_chars = 4000)
        if st.form_submit_button('Prediksi emosi', type = 'primary'):
            st.session_state.pop('analysis', None)
            analyze([sentence], 'Satu kalimat')

if 'analysis' in st.session_state:
    origin, output, previous = st.session_state.analysis
    if settings != previous:
        st.info('Pengaturan berubah. Jalankan analisis lagi untuk melihat hasil baru.')
    else:
        st.divider()
        st.subheader('Hasil analisis')
        st.text(origin + '. Hasil hanya mencakup ulasan unik yang berhasil dibaca.')
        primary = output[arms[0]]
        table = primary.copy()

        if compare:
            other = output['dapt_mtl']
            changed = primary.Emosi.ne(other.Emosi)
            st.write(f'Kedua model memberi label berbeda pada **{changed.sum()} dari {len(primary)} ulasan**.')

            for key, column in zip(arms, st.columns(2)):
                with column:
                    st.markdown('**' + NAMES[key] + '**')
                    summary(output[key])

            table = pd.DataFrame({
                'Ulasan': primary.Ulasan,
                'Kontrol': primary.Emosi,
                'Keyakinan kontrol': primary.Keyakinan,
                'DAPT + MTL': other.Emosi,
                'Keyakinan MTL': other.Keyakinan,
                'Sentimen': other.Sentimen,
                'Berbeda': changed.map({True: 'Ya', False: 'Tidak'}),
                'Catatan': (primary.Catatan.ne('') | other.Catatan.ne('')).map({True: 'Kurang yakin', False: ''})
            })
            for key, values in output.items():
                for col in values:
                    if col.startswith('P '):
                        table['P ' + key + ' ' + col[2:]] = values[col]
        else:
            st.write('Model **' + NAMES[selected] + '**')
            summary(primary)

        st.subheader('Rincian ulasan')
        labels = st.multiselect('Filter emosi pada salah satu model' if compare else 'Filter emosi',
                                list(LABELS), key = 'emotion_filter', placeholder = 'Semua emosi')
        visible = pd.Series(True, index = table.index)
        if labels:
            visible = primary.Emosi.isin(labels)
            if compare:
                visible = visible | other.Emosi.isin(labels)

        if compare and st.checkbox('Hanya prediksi berbeda', key = 'diff_filter'):
            visible = visible & changed

        shown = table[visible]
        if shown.empty:
            st.info('Tidak ada ulasan yang memenuhi filter.')
        else:
            show_table(shown)
            st.caption('Kurang yakin berarti probabilitas tertinggi di bawah 50% pada setidaknya satu model.')
            with st.expander('Contoh dengan keyakinan tertinggi per emosi'):
                for key, values in output.items():
                    st.markdown('**' + NAMES[key] + '**')
                    for label, group in values[visible].groupby('Emosi'):
                        best = group.loc[group.Keyakinan.idxmax()]
                        st.write(f'{label} ({best.Keyakinan:.1f}%)')
                        st.text(best.Ulasan)

            st.download_button('Unduh hasil sesuai filter', export_csv(shown), 'hasil_emosi.csv', 'text/csv')

st.divider()
st.caption('Prototipe penelitian PRDECT-ID. Macro F1 ensemble berkisar 65% sampai 71%. Demo menggunakan satu seed. '
           'Fear dan Sadness sering tertukar. Keyakinan model tidak menjamin prediksi benar.')
st.caption('Untuk demo akademik skala kecil. Teks dan CSV hanya diproses selama sesi. Hasil akses tautan publik '
           'tersimpan di memori hingga lima menit. Hindari memasukkan data pribadi.')
