from pathlib import Path
import json
from flask import Flask, Blueprint, render_template, abort, request, send_from_directory
ROOT = Path(__file__).parent
learning = Blueprint('learning', __name__, template_folder='templates')
CHAPTERS = json.loads((ROOT/'content.json').read_text(encoding='utf-8'))
@learning.route('/chapters')
def chapters():
    q=request.args.get('q','').strip()
    items=[c for c in CHAPTERS if not q or q.lower() in (c['title']+str(c['points'])).lower()]
    return render_template('learning.html', chapters=items, selected=None, q=q, slides=False)
@learning.route('/chapters/<chapter_id>')
def chapter(chapter_id):
    c=next((c for c in CHAPTERS if c['id']==chapter_id),None)
    if c is None: abort(404)
    return render_template('learning.html',chapters=CHAPTERS,selected=c,q='',slides=False)
@learning.route('/slides')
def slides():
    return render_template('learning.html',chapters=CHAPTERS,selected=None,q='',slides=True)
@learning.route('/slides/<chapter_id>/pdf')
def pdf(chapter_id):
    c=next((c for c in CHAPTERS if c['id']==chapter_id),None)
    if c is None: abort(404)
    return send_from_directory(ROOT/'slides',c['file'])
