"""Step through every file in Data/ in napari, with LoG peaks (from log_peak_survey.py) colored
by LoG amplitude, and record a chosen per-file LoG threshold to peak_thresholds.csv.

Usage: python view_peaks.py [substring of short file name to start at]
Without an argument it starts at the first file that has no saved threshold yet.
Saved thresholds are reloaded when you revisit a file, so you can stop and resume.
"""
import glob
import os
import sys
import xml.etree.ElementTree as ET
from datetime import datetime

import czifile
import napari
import numpy as np
import pandas as pd
from magicgui import widgets

from log_peak_survey import CHANNEL, short_name

THRESH_CSV = 'peak_thresholds.csv'
DEFAULT_THRESHOLD = 6000


def get_czi_scale(fname):
    with czifile.CziFile(fname) as czi:
        root = ET.fromstring(czi.metadata())
    scale_um = {
        d.get('Id'): float(d.find('Value').text) * 1e6
        for d in root.findall('.//Scaling/Items/Distance')
    }
    img = np.squeeze(czifile.imread(fname))
    return img, (scale_um['Z'], scale_um['Y'], scale_um['X'])


def load_thresholds():
    if os.path.exists(THRESH_CSV):
        return pd.read_csv(THRESH_CSV).set_index('file')
    return pd.DataFrame(columns=['fname', 'threshold', 'n_peaks', 'n_total', 'saved_at']).rename_axis('file')


def main(start_key=None):
    fnames = sorted(glob.glob('Data/*.czi'))
    names = [short_name(f) for f in fnames]
    all_pk = pd.read_csv('results/log_peaks.csv.gz')
    thresholds = load_thresholds()

    if start_key:
        idx = next(i for i, n in enumerate(names) if start_key in n)
    else:
        idx = next((i for i, n in enumerate(names) if n not in thresholds.index), 0)

    viewer = napari.Viewer()
    state = {'idx': idx, 'pk': None, 'points': None}

    info = widgets.Label()
    slider = widgets.Slider(label='LoG threshold', min=1000, max=13000, step=100,
                            value=DEFAULT_THRESHOLD)
    count = widgets.Label()
    prev_btn = widgets.PushButton(text='< Prev')
    save_btn = widgets.PushButton(text='Save && Next >')
    skip_btn = widgets.PushButton(text='Skip >')
    nav = widgets.Container(widgets=[prev_btn, save_btn, skip_btn], layout='horizontal', labels=False)
    panel = widgets.Container(widgets=[info, slider, count, nav])
    viewer.window.add_dock_widget(panel, name='Peak threshold', area='right')

    def apply_threshold(t=None):
        t = slider.value if t is None else t
        pk, points = state['pk'], state['points']
        if points is None:
            return
        points.shown = pk['LoG_amp'].values >= t
        count.value = f'{points.shown.sum()} / {len(pk)} peaks >= {t}'

    def show(i):
        state['idx'] = i
        fname, name = fnames[i], names[i]
        img, scale = get_czi_scale(fname)
        pk = all_pk[all_pk['file'] == name].reset_index(drop=True)
        pk['saturated'] = pk['raw'] >= 4095
        state['pk'] = pk

        viewer.layers.clear()
        viewer.title = name
        viewer.add_image(img[CHANNEL], name=f'ch{CHANNEL} HCR', scale=scale,
                         colormap='gray', contrast_limits=(0, 2000))
        viewer.add_image(img[-1], name='Hoechst', scale=scale, colormap='blue',
                         blending='additive', visible=False)
        state['points'] = viewer.add_points(
            pk[['z', 'y', 'x']].values,
            features=pk[['LoG_amp', 'raw', 'saturated']],
            name='LoG peaks',
            size=10,
            face_color='transparent',
            border_color='LoG_amp',
            border_colormap='turbo',
            border_contrast_limits=(1000, 13000),
            border_width=0.2,
            out_of_slice_display=True,
            scale=scale,
        )
        viewer.reset_view()

        saved = name in thresholds.index
        t = int(thresholds.loc[name, 'threshold']) if saved else DEFAULT_THRESHOLD
        n_done = sum(n in thresholds.index for n in names)
        info.value = (f'{i + 1}/{len(names)}: {name}\n'
                      f'{"saved threshold " + str(t) if saved else "not yet saved"}'
                      f'  ({n_done}/{len(names)} done)')
        with slider.changed.blocked():
            slider.value = t
        apply_threshold(t)

    def save():
        name, t = names[state['idx']], int(slider.value)
        thresholds.loc[name] = [fnames[state['idx']], t, int((state['pk']['LoG_amp'] >= t).sum()), len(state['pk']),
                                datetime.now().isoformat(timespec='seconds')]
        thresholds.sort_index().to_csv(THRESH_CSV)
        print(f'saved {name}: {t}', flush=True)

    def go(step):
        i = state['idx'] + step
        if 0 <= i < len(names):
            show(i)
        else:
            viewer.status = 'No more files in that direction'
            if i >= len(names):
                info.value = info.value.split('\n')[0] + '\nLast file - all done?'

    slider.changed.connect(lambda v: apply_threshold(v))
    prev_btn.clicked.connect(lambda: go(-1))
    skip_btn.clicked.connect(lambda: go(1))
    save_btn.clicked.connect(lambda: (save(), go(1)))

    show(idx)
    napari.run()


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else None)
