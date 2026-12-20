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

from language import INDONESIAN
from model import LABELS, NAMES, predict
from scraper import ReviewsUnavailable, ScraperError, fetch_reviews
from utils import COLORS, clean, export_csv, read_csv, results



def translate(text):
    if st.session_state.get('language') != 'Bahasa Indonesia':
        return text

    if text.startswith('Page unavailable (HTTP '):
        return text.replace('Page unavailable', 'Halaman tidak tersedia')

    if ' did not respond after two attempts.' in text:
        site = translate(text.split(' did not respond')[0])
        return site + ' belum merespons setelah dua percobaan.'

    return INDONESIAN.get(text, text)


def localize_table(frame):
    if st.session_state.language == 'English':
        return frame

    view = frame.copy()
    for column in view:
        if column in ('Emotion', 'Sentiment', 'Note', 'Disagreement', *NAMES.values()):
            view[column] = view[column].map(translate)

    def header(name):
        if name.startswith('Confidence '):
            return translate('Confidence ') + name[11:]
        if name.startswith('P '):
            prefix, label = name.rsplit(' ', 1)
            return prefix + ' ' + translate(label) if label != 'positive' else prefix + ' positif'
        return translate(name)

    return view.rename(columns = header)


def keep_inputs():
    for key in ('comparison', 'limit', 'manual_reviews', 'copied_reviews', 'single', 'product_url', 'emotion_filter', 'diff_filter'):
        if key in st.session_state:
            st.session_state[key] = st.session_state[key]


st.set_page_config(page_title = translate('Emotions in Product Reviews'), layout = 'wide')

sample = Path(__file__).with_name('sample_reviews.csv').read_bytes()



def analyze(items, origin):
    texts = clean(items, limit)
    if not texts:
        st.warning(translate('Enter at least one review with text.'))
        return

    progress = st.progress(0.0)
    output = {}
    try:
        for index, key in enumerate(arms):
            with st.spinner(translate('Running ') + NAMES[key] + '...'):
                def update(fraction):
                    progress.progress((index + fraction) / len(arms))

                scores, sentiment = predict(texts, key, update)
                output[key] = results(texts, scores, sentiment)
                update(1.0)

        st.session_state.analysis = (origin, output, settings)
        st.session_state.pop('emotion_filter', None)
        st.session_state.pop('diff_filter', None)

    except FileNotFoundError:
        st.error(translate('The model is still loading. Please try again shortly.'))
    except Exception as exc:
        st.error(translate('The model could not process these reviews. Try fewer reviews or check the model configuration.'))
        print('Prediction error', type(exc).__name__, flush = True)
    finally:
        progress.empty()


def charts(frame):
    counts = frame.groupby('Emotion').size().reindex(LABELS, fill_value = 0)
    values = counts.rename('Count').reset_index()
    values['Share'] = values.Count / len(frame)
    values['Score'] = frame.groupby('Emotion').Confidence.mean().reindex(LABELS).values
    single = len(frame) == 1

    if single:
        values['Score'] = [frame.iloc[0]['P ' + name] * 100 for name in LABELS]

    values['Emotion'] = values.Emotion.map(translate)
    labels = [translate(label) for label in LABELS]
    palette = alt.Scale(domain = labels, range = [COLORS[k] for k in LABELS])
    color = alt.Color('Emotion:N', scale = palette, legend = None)
    base = alt.Chart(values)
    if not single:
        ring = base.mark_arc(innerRadius = 58, outerRadius = 91, stroke = 'white').encode(
            theta = 'Count:Q',
            color = alt.Color('Emotion:N', scale = palette, legend = alt.Legend(orient = 'right', title = None)),
            tooltip = [alt.Tooltip('Emotion:N', title = translate('Emotion')), alt.Tooltip('Count:Q', title = translate('Count')), alt.Tooltip('Share:Q', title = translate('Share'), format = '.1%')]
        )
        areas = st.columns([1, 1.2]) if not compare else [st.container(), st.container()]
        areas[0].markdown('**' + translate('Emotion distribution') + '**')
        areas[0].altair_chart(ring.properties(height = 210), width = 'stretch')

    target = st.container() if single else areas[1]
    target.markdown('**' + translate('Probability by emotion') + '**' if single else '**' + translate('Average confidence by predicted emotion') + '**')
    bars = base.encode(
        x = alt.X('Score:Q', scale = alt.Scale(domain = [0, 100]), axis = alt.Axis(title = translate('Percent'))),
        y = alt.Y('Emotion:N', sort = labels, title = None),
        tooltip = [alt.Tooltip('Emotion:N', title = translate('Emotion')), alt.Tooltip('Score:Q', format = '.2f', title = translate('Percent'))]
    )
    bars = bars.mark_bar(size = 23, cornerRadiusEnd = 3).encode(color = color) + bars.mark_text(
        align = 'left', dx = 5, color = '#142C4A'
    ).encode(text = alt.Text('Score:Q', format = '.1f'))
    target.altair_chart(bars.properties(height = 192).configure_view(strokeWidth = 0), width = 'stretch')


def emotion_color(label):
    return 'background-color: ' + {translate(k): v for k, v in COLORS.items()}[label] + '35'


def show_table(frame):
    columns = [k for k in frame if not k.startswith('P ')]
    view = frame[columns].copy()
    emotions = [k for k in columns if k == translate('Emotion') or k in NAMES.values()]
    styled = view.style.map(emotion_color, subset = emotions)
    settings = {translate('Review'): st.column_config.TextColumn(translate('Review'), width = 'large')}

    for col in columns:
        if col.startswith(translate('Confidence')):
            settings[col] = st.column_config.ProgressColumn(col, min_value = 0, max_value = 100, format = '%.1f%%')

    st.dataframe(styled, column_config = settings, hide_index = True, width = 'stretch')


def summary(frame):
    counts = frame.Emotion.value_counts()
    dominant = ', '.join(translate(label) for label in counts[counts == counts.max()].index)
    cols = st.columns(3 if 'Sentiment' in frame else 2)
    cols[0].metric(translate('Unique reviews'), len(frame))
    cols[1].metric(translate('Top emotion'), dominant if len(dominant) < 14 else translate('Tie'))

    if len(dominant) >= 14:
        st.caption(translate('The most frequent emotions are ') + dominant + '.')

    if 'Sentiment' in frame:
        if len(frame) == 1:
            cols[2].metric(translate('Sentiment'), translate(frame.Sentiment.iloc[0]))
        else:
            cols[2].metric(translate('Positive'), f"{frame.Sentiment.eq('Positive').mean():.1%}")

    charts(frame)


with st.sidebar:
    st.header(translate('Settings'))
    st.selectbox('Language / Bahasa', ['English', 'Bahasa Indonesia'], key = 'language', on_change = keep_inputs)
    st.caption(translate('The first prediction may take a minute while the model loads.'))
    selected = st.selectbox('Model', list(NAMES), format_func = NAMES.get)
    compare = st.checkbox(translate('Compare both models'), key = 'comparison')
    limit = st.slider(translate('Maximum unique reviews'), 1, 100, 50, key = 'limit')
    arms = ['kontrol', 'dapt_mtl'] if compare else [selected]
    settings = (tuple(arms), limit)

    st.divider()
    st.markdown('**IndoBERT Large**')
    st.caption(translate('Reviews were grouped by product for training and testing. Both models use seed 128. DAPT + MTL uses a sentiment loss weight of 0.2.'))
    sample_file = sample.replace(b'review', b'ulasan', 1) if st.session_state.language == 'Bahasa Indonesia' else sample
    st.download_button(translate('Download 15 sample reviews'), sample_file, 'sample_reviews.csv', 'text/csv')
    if st.button(translate('Clear results')):
        st.session_state.pop('analysis', None)
        st.session_state.pop('missing_reviews', None)

st.title(translate('Emotions in Product Reviews'))
st.write(translate('Identify emotions in Indonesian product reviews and compare predictions from two IndoBERT models.'))

a, b, c, d = st.tabs([translate('Product link'), translate('Paste reviews'), translate('Upload CSV'), translate('Single review')])

with a:
    with st.form('product'):
        url = st.text_input(translate('Tokopedia or Shopee product link'), key = 'product_url', max_chars = 2048, placeholder = 'https://www.tokopedia.com/store/product')
        st.caption(translate('Paste a product link or a message containing one link. The app fetches reviews directly from the first public page.'))
        go = st.form_submit_button(translate('Fetch and analyze'), type = 'primary')

    if go:
        st.session_state.pop('analysis', None)
        st.session_state.pop('missing_reviews', None)
        st.session_state.pop('copied_reviews', None)
        try:
            with st.spinner(translate('Fetching reviews from the marketplace. The app will retry once if the connection times out.')):
                site, product, items = fetch_reviews(url, limit)
            analyze(items, (site, product))
        except ReviewsUnavailable as exc:
            st.session_state.missing_reviews = (str(exc), exc.product_url)
        except ScraperError as exc:
            st.warning(translate(str(exc)))

    if 'missing_reviews' in st.session_state:
        message, product_url = st.session_state.missing_reviews
        st.info(translate(message))
        if product_url:
            st.link_button(translate('Open product page'), product_url)

        with st.form('copied'):
            pasted = st.text_area(translate('Paste customer reviews here, one per line'),
                                  key = 'copied_reviews', height = 120, max_chars = 400000)
            if st.form_submit_button(translate('Analyze pasted reviews'), type = 'primary'):
                st.session_state.pop('analysis', None)
                analyze(pasted.splitlines(), 'Manually pasted reviews')

    if st.button(translate('Try 15 sample reviews')):
        st.session_state.pop('analysis', None)
        analyze(read_csv(sample).review.tolist(), 'Illustrative sample reviews')

with b:
    lines = st.text_area(translate('One Indonesian review per line'), height = 145, max_chars = 400000, key = 'manual_reviews',
                         placeholder = 'Bahan lembut dan jahitannya rapi.\nKecewa, barang yang datang berbeda.')
    if st.button(translate('Analyze reviews'), type = 'primary'):
        st.session_state.pop('analysis', None)
        analyze(lines.splitlines(), 'Pasted reviews')

with c:
    upload = st.file_uploader(translate('UTF-8 CSV file with column headers'), type = 'csv')
    if upload is not None:
        try:
            data = read_csv(upload.getvalue())
            col = st.selectbox(translate('Review column'), data.columns.tolist())
            st.caption(translate('The app reads the first 5,000 rows and skips blank and duplicate reviews.'))
            if st.button(translate('Analyze CSV'), type = 'primary'):
                st.session_state.pop('analysis', None)
                analyze(data[col].tolist(), 'CSV')
        except (ValueError, UnicodeError, pd.errors.ParserError):
            st.warning(translate('Check that the CSV contains reviews, has column headers and uses UTF-8 encoding.'))

with d:
    with st.form('one'):
        sentence = st.text_input(translate('Enter one review in Indonesian'), key = 'single', value = 'Dusnya robek dan kemasannya terbuka.', max_chars = 4000)
        if st.form_submit_button(translate('Predict emotion'), type = 'primary'):
            st.session_state.pop('analysis', None)
            analyze([sentence], 'Single review')

if 'analysis' in st.session_state:
    origin, output, previous = st.session_state.analysis
    if settings != previous:
        st.info(translate('Settings changed. Run the analysis again to update your results.'))
    else:
        st.divider()
        st.subheader(translate('Analysis results'))
        if isinstance(origin, tuple):
            source = origin[0] + ', ' + translate('first page') + ' (' + origin[1] + ')'
        else:
            source = translate(origin)
        st.text(source + '. ' + translate('Results include only unique reviews that the app could read.'))
        primary = output[arms[0]]
        table = primary.copy()

        if compare:
            other = output['dapt_mtl']
            changed = primary.Emotion.ne(other.Emotion)
            st.write(translate('The models disagreed on **{} of {}** reviews.').format(changed.sum(), len(primary)))

            for key, column in zip(arms, st.columns(2)):
                with column:
                    st.markdown('**' + NAMES[key] + '**')
                    summary(output[key])

            table = pd.DataFrame({
                'Review': primary.Review,
                NAMES['kontrol']: primary.Emotion,
                'Confidence ' + NAMES['kontrol']: primary.Confidence,
                NAMES['dapt_mtl']: other.Emotion,
                'Confidence ' + NAMES['dapt_mtl']: other.Confidence,
                'Sentiment': other.Sentiment,
                'Disagreement': changed.map({True: 'Yes', False: 'No'}),
                'Note': (primary.Note.ne('') | other.Note.ne('')).map({True: 'Low confidence', False: ''})
            })
            for key, values in output.items():
                for col in values:
                    if col.startswith('P '):
                        table['P ' + NAMES[key] + ' ' + col[2:]] = values[col]
        else:
            st.write('Model **' + NAMES[selected] + '**')
            summary(primary)

        st.subheader(translate('Review details'))
        labels = st.multiselect(translate('Filter by emotion from either model') if compare else translate('Filter by emotion'),
                                list(LABELS), format_func = translate, key = 'emotion_filter', placeholder = translate('All emotions'))
        visible = pd.Series(True, index = table.index)
        if labels:
            visible = primary.Emotion.isin(labels)
            if compare:
                visible = visible | other.Emotion.isin(labels)

        if compare and st.checkbox(translate('Show only disagreements'), key = 'diff_filter'):
            visible = visible & changed

        shown = table[visible]
        if shown.empty:
            st.info(translate('No reviews match these filters.'))
        else:
            show_table(localize_table(shown))
            st.caption(translate('Low confidence means at least one model assigned less than 50% probability to its top prediction.'))
            with st.expander(translate('Most confident prediction for each emotion')):
                for key, values in output.items():
                    st.markdown('**' + NAMES[key] + '**')
                    for label, group in values[visible].groupby('Emotion'):
                        best = group.loc[group.Confidence.idxmax()]
                        st.write(f'{translate(label)} ({best.Confidence:.1f}%)')
                        st.text(best.Review)

            st.download_button(translate('Download filtered results'), export_csv(localize_table(shown)), translate('emotion_results.csv'), 'text/csv')

st.divider()
st.caption(translate('This PRDECT-ID research demo uses one training seed. Ensembles scored approximately 65% to 71% macro F1 in the study.') + ' ' +
           translate('The models often confuse Fear and Sadness. Even confident predictions can be wrong.'))
st.caption(translate('Results are available only during this session. Please leave out personal information.'))
