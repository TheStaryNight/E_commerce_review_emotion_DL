import io

import pandas as pd

from model import LABELS


COLORS = {
    'Anger': '#D9534F',
    'Fear': '#8A63C8',
    'Happy': '#F2B705',
    'Love': '#E5528B',
    'Sadness': '#4C78C9'
}


def clean(items, limit):
    unique = {}

    for item in items:
        if not isinstance(item, str):
            continue

        text = ' '.join(item.split())
        if text:
            unique.setdefault(text.casefold(), text[:4000])

        if len(unique) >= limit:
            break

    return list(unique.values())


def read_csv(data):
    if len(data) > 3 * 1024 * 1024:
        raise ValueError('CSV files must be 3 MB or smaller.')

    first = data.decode('utf-8-sig').splitlines()
    if not first:
        raise ValueError('The file is empty.')

    separator = max([',', '\t', chr(59)], key = first[0].count)
    frame = pd.read_csv(
        io.BytesIO(data), sep = separator, dtype = str, keep_default_na = False,
        encoding = 'utf-8-sig', nrows = 5000, index_col = False
    )
    if frame.empty:
        raise ValueError('The CSV needs column headers and at least one row of data.')

    return frame


def results(texts, scores, sentiment):
    df = pd.DataFrame({
        'Review': texts,
        'Emotion': [LABELS[i] for i in scores.argmax(1)],
        'Confidence': (scores.max(1) * 100).round(2),
        'Note': ['Low confidence' if x < 0.5 else '' for x in scores.max(1)]
    })

    if sentiment is not None:
        df['Sentiment'] = ['Positive' if p > 0.5 else 'Negative' for p in sentiment]
        df['P positive'] = sentiment.round(5)

    for i, label in enumerate(LABELS):
        df['P ' + label] = scores[:, i].round(6)

    return df


def export_csv(frame):
    safe = frame.copy()
    column = 'Review' if 'Review' in safe else 'Ulasan'
    safe[column] = safe[column].map(lambda t: "'" + t if t.lstrip().startswith(('=', '-', '+', '@')) else t)
    return safe.to_csv(index = False).encode('utf-8-sig')
