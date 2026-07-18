# -*- coding: utf-8 -*-
import sys
import os
from pathlib import Path
import threading
from datetime import datetime

from flask import Flask, render_template, jsonify, send_file, request, send_from_directory
from flask_socketio import SocketIO, emit

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ai_multiagent_system.workflow.executor import run_analysis
from ai_multiagent_system.ppt.ppt_generator import generate_ppt

app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv("FLASK_SECRET_KEY") or os.urandom(24)
app.config['MAX_CONTENT_LENGTH'] = 100 * 1024 * 1024  # 100 MB upload limit
socketio = SocketIO(
    app,
    cors_allowed_origins=os.getenv("FLASK_CORS_ORIGINS", "*"),
    async_mode='threading'
)

latest_report = ""
ppt_generation_state = {
    "sid": None,
    "status": "idle",
    "process": 0,
    "ppt_url": None,
    "error": None
}

# Per-session state for multi-round conversations
# key: socket session id, value: WorkflowState
session_states: dict = {}

# Upload folder for RAG files
UPLOAD_DIR = PROJECT_ROOT / 'uploads' / 'rag'
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

# Upload folder for per-query attachments (temporary, deleted after analysis)
ATTACH_DIR = PROJECT_ROOT / 'uploads' / 'attachments'
ATTACH_DIR.mkdir(parents=True, exist_ok=True)

# Chart cache directory
CHART_DIR = PROJECT_ROOT / 'ppt_cache' / 'charts'
CHART_DIR.mkdir(parents=True, exist_ok=True)


@app.route('/chart/<path:filename>')
def serve_chart(filename):
    """Serve generated chart images."""
    name = Path(filename).name
    return send_from_directory(str(CHART_DIR), name)


# Track which RAG files were uploaded per socket session so we can clean up on disconnect
# key: socket sid, value: list of filenames
session_rag_files: dict = {}

# Track per-session query attachments: key: sid, value: list of {name, path}
session_attach_files: dict = {}


@app.route('/')
def index():
    return render_template('index.html')


@app.route('/upload_rag', methods=['POST'])
def upload_rag():
    """Upload a file to the RAG knowledge base with progress feedback."""
    sid = request.args.get('sid', '')
    try:
        f = request.files.get('file')
        if not f:
            return jsonify({'error': 'no file'}), 400
        fname = f.filename
        dest = UPLOAD_DIR / fname
        f.save(str(dest))

        # Track file per session for cleanup
        if sid:
            session_rag_files.setdefault(sid, []).append(fname)

        # Notify start of parsing
        socketio.emit('file_parse_progress', {
            'filename': fname, 'stage': 'parsing', 'percent': 10,
            'message': f'正在解析 {fname}...'
        })

        try:
            from ai_multiagent_system.rag.ingest_data import ingest_file
            socketio.emit('file_parse_progress', {
                'filename': fname, 'stage': 'indexing', 'percent': 60,
                'message': f'正在向量化 {fname}...'
            })
            ingest_file(str(dest))
            socketio.emit('file_parse_progress', {
                'filename': fname, 'stage': 'done', 'percent': 100,
                'message': f'{fname} 建索完成'
            })
        except Exception as e:
            print(f'[RAG ingest warning] {e}')
            socketio.emit('file_parse_progress', {
                'filename': fname, 'stage': 'error', 'percent': 0,
                'message': f'{fname} 建索失败: {str(e)}'
            })
        return jsonify({'ok': True, 'name': fname})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/upload_attachment', methods=['POST'])
def upload_attachment():
    """Upload a query-attached file (not RAG). Parsed at analysis time, deleted after."""
    sid = request.args.get('sid', '')
    try:
        f = request.files.get('file')
        if not f:
            return jsonify({'error': 'no file'}), 400
        fname = f.filename
        # Store in a per-session subdirectory
        sess_dir = ATTACH_DIR / (sid or 'default')
        sess_dir.mkdir(parents=True, exist_ok=True)
        dest = sess_dir / fname
        f.save(str(dest))
        if sid:
            session_attach_files.setdefault(sid, []).append({'name': fname, 'path': str(dest)})
        return jsonify({'ok': True, 'name': fname, 'path': str(dest)})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@socketio.on('disconnect')
def handle_disconnect():
    """Clean up RAG files and index entries uploaded during this session."""
    sid = None
    try:
        from flask import request as flask_request
        sid = flask_request.sid
    except Exception:
        pass

    files = session_rag_files.pop(sid, []) if sid else []
    if not files:
        return

    try:
        from ai_multiagent_system.rag.ingest_data import remove_file_from_index
        for fname in files:
            # Remove from index
            remove_file_from_index(fname)
            # Delete physical file
            fpath = UPLOAD_DIR / fname
            if fpath.exists():
                fpath.unlink(missing_ok=True)
            print(f'[RAG cleanup] 已删除会话文件: {fname}')
    except Exception as e:
        print(f'[RAG cleanup error] {e}')

    # Clean up query attachment files
    attach_files = session_attach_files.pop(sid, [])
    for af in attach_files:
        try:
            p = Path(af.get('path', ''))
            if p.exists():
                p.unlink(missing_ok=True)
        except Exception:
            pass
    # Remove empty session attachment directory
    if sid:
        sess_dir = ATTACH_DIR / sid
        try:
            if sess_dir.exists():
                sess_dir.rmdir()
        except Exception:
            pass

    # Also clean up per-session state
    session_states.pop(sid, None)


@socketio.on('start_analysis')
def handle_analysis(data):
    global latest_report, ppt_generation_state
    sid = None
    try:
        from flask import request as flask_request
        sid = flask_request.sid
    except Exception:
        pass

    question = data.get('question', '').strip()
    mode = data.get('mode', 'online')
    generate_ppt_option = data.get('generate_ppt', False)
    use_rag = data.get('use_rag', False)
    rag_mode = data.get('rag_mode', 'builtin')
    ppt_engine = data.get('ppt_engine', 'local')
    round_num = data.get('round', 1)

    if mode not in ('online', 'offline'):
        mode = 'online'

    if mode == 'offline':
        llm_provider = 'ollama'
        ppt_engine = 'local'
        data['ppt_language'] = 'cn'
        data['ppt_card_note'] = False
        data['ppt_figure'] = False
        data['ppt_search'] = False
        data['ppt_template_id'] = ''
    else:
        llm_provider = 'deepseek'
        ppt_engine = 'xfyun'

    if not question:
        emit('error', {'message': '\u8bf7\u8f93\u5165\u5546\u4e1a\u95ee\u9898'})
        return

    previous_state = session_states.get(sid) if sid else None
    if previous_state is None and round_num > 1:
        round_num = 1

    # Collect uploaded attachments for this round, then clear so next round starts fresh
    uploaded_files = list(session_attach_files.get(sid, [])) if sid else []
    if sid and sid in session_attach_files:
        session_attach_files[sid] = []  # reset for next round

    def stream_callback(chunk: str):
        try:
            socketio.emit('stream_chunk', {'chunk': chunk})
        except Exception as e:
            print(f"\u6d41\u5f0f\u8f93\u51fa\u5931\u8d25: {e}")

    # Agents that stream output via stream_chunk — node_completed must NOT
    # re-emit new_message for these or the content appears twice in the UI.
    # Each string is matched as a substring of the agent name used in emitter calls:
    #   market_analysis  -> "📊 市场专家"
    #   financial_analysis -> "💰 财务专家"
    #   risk_analysis    -> "⚠️ 风险专家"
    #   strategy_analysis -> "🎓 战略顾问"
    #   summary          -> "📄 总结专家"
    #   ppt_agent        -> "🎨 PPT 内容专家"
    #   chart_agent      -> "📊 可视化图表专家"
    #   query_optimizer  -> (streams via stream_callback)
    _STREAMING_AGENTS = {
        '市场专家',
        '财务专家',
        '风险专家',
        '战略顾问',
        '总结专家',
        'PPT 内容专家',
        '可视化图表专家',
        '提示词优化',
        '报告生成',
        '上下文压缩专家', '压缩专家',
        '文件解析',
    }

    def emit_callback(event_type: str, event_data: dict):
        try:
            if event_type == "node_completed":
                agent = event_data.get('agent', '')
                # Skip streaming agents — already rendered via stream_chunk
                if any(a in agent for a in _STREAMING_AGENTS):
                    stage = event_data.get('stage', '')
                    if stage:
                        socketio.emit('stage_done', {'stage': stage})
                    return
                # Non-streaming agents → show as message
                content = event_data.get('metadata', {}).get('summary', event_data.get('content', ''))
                if content:
                    socketio.emit('new_message', {'agent': agent, 'content': content})
            elif event_type == "stage_started":
                socketio.emit('stage_started', event_data)
            elif event_type == "stage_done":
                socketio.emit('stage_done', event_data)
            elif event_type == "charts_ready":
                socketio.emit('charts_ready', event_data)
            elif event_type == "new_message":
                socketio.emit('new_message', event_data)
            elif event_type == "analysis_completed":
                socketio.emit('analysis_completed', event_data)
            elif event_type == "analysis_error":
                print(f"[\u8282\u70b9\u9519\u8bef] {event_data.get('content', '')}")
            elif event_type == "rag_progress":
                socketio.emit('rag_progress', event_data)
            elif event_type == "file_parse_progress":
                socketio.emit('file_parse_progress', event_data)
        except Exception as e:
            print(f"\u4e8b\u4ef6\u53d1\u5c04\u5931\u8d25: {e}")

    def run_analysis_thread():
        global latest_report, ppt_generation_state
        try:
            result = run_analysis(
                question=question,
                use_rag=use_rag,
                generate_ppt=generate_ppt_option,
                llm_provider=llm_provider,
                ppt_provider=ppt_engine,
                mode=mode,
                emit_callback=emit_callback,
                stream_callback=stream_callback,
                previous_state=previous_state,
                uploaded_files=uploaded_files,
            )
            if isinstance(result, tuple) and len(result) == 4:
                report, _, ppt_query, new_state = result
                new_state.mode = mode
                new_state.llm_provider = llm_provider
                new_state.ppt_provider = ppt_engine
                new_state.ppt_language = data.get('ppt_language', 'cn')
                new_state.ppt_card_note = data.get('ppt_card_note', False)
                new_state.ppt_figure = data.get('ppt_figure', False)
                new_state.ppt_search = data.get('ppt_search', False)
                new_state.ppt_template_id = data.get('ppt_template_id', '')
                if sid:
                    session_states[sid] = new_state
            elif isinstance(result, tuple):
                report = result[0]
                ppt_query = result[2] if len(result) > 2 else ''
            else:
                report = str(result)
                ppt_query = ''

            latest_report = report

            socketio.emit('analysis_complete', {
                'report': report,
                'end_time': datetime.now().isoformat()
            })

            if generate_ppt_option:
                try:
                    socketio.emit('new_message', {'agent': '\u7cfb\u7edf', 'content': '\U0001f3a8 \u6b63\u5728\u751f\u6210 PPT...'})
                    # Emit initial progress
                    socketio.emit('ppt_progress', {'process': 0, 'status': 'processing'})

                    def ppt_progress_callback(process, status):
                        ppt_generation_state['process'] = process
                        ppt_generation_state['status'] = status
                        socketio.emit('ppt_progress', {'process': process, 'status': status})

                    ppt_input = ppt_query if ppt_query else report

                    if mode == 'offline':
                        from ai_multiagent_system.ppt.local_ppt_generator import generate_local_ppt
                        res = generate_local_ppt(
                            report=ppt_input,
                            output_path=Path('analysis_report.pptx'),
                            progress_callback=ppt_progress_callback,
                        )
                    else:
                        from ai_multiagent_system.ppt.xfyun_ppt_api import create_and_wait_ppt
                        res_raw = create_and_wait_ppt(
                            query=ppt_input,
                            output_path=Path('analysis_report.pptx'),
                            progress_callback=ppt_progress_callback,
                            language=data.get('ppt_language', 'cn'),
                            card_note=data.get('ppt_card_note', False),
                            figure=data.get('ppt_figure', False),
                            template_id=data.get('ppt_template_id', ''),
                        )
                        res = {
                            'success': res_raw.get('success', False),
                            'ppt_url': res_raw.get('ppt_url', ''),
                            'error': res_raw.get('error', '')
                        }

                    ppt_generation_state['status'] = 'completed' if res.get('success') else 'failed'
                    ppt_generation_state['ppt_url'] = res.get('ppt_url', '')
                    socketio.emit('ppt_ready', {
                        'filename': 'analysis_report.pptx',
                        'ppt_url': res.get('ppt_url', ''),
                        'success': res.get('success', False)
                    })
                    if res.get('success'):
                        msg = '\u2705 PPT \u751f\u6210\u5b8c\u6210\uff01'
                    else:
                        msg = '\u26a0\ufe0f PPT \u7ed3\u679c: ' + res.get('error', '\u8bf7\u68c0\u67e5\u65e5\u5fd7')
                    socketio.emit('new_message', {'agent': '\u7cfb\u7edf', 'content': msg})
                except Exception as e:
                    ppt_generation_state['status'] = 'failed'
                    ppt_generation_state['error'] = str(e)
                    socketio.emit('new_message', {
                        'agent': '\u7cfb\u7edf',
                        'content': f'\u26a0\ufe0f PPT \u751f\u6210\u5f02\u5e38: {str(e)}'
                    })
                    socketio.emit('ppt_ready', {
                        'filename': 'analysis_report.pptx',
                        'ppt_url': '',
                        'success': False
                    })
            else:
                socketio.emit('new_message', {'agent': '\u7cfb\u7edf', 'content': '\u2705 \u5206\u6790\u5b8c\u6210\uff01'})
                socketio.emit('all_done', {})
        except Exception as e:
            socketio.emit('error', {'message': f'\u5206\u6790\u5931\u8d25\uff1a{str(e)}'})

    thread = threading.Thread(target=run_analysis_thread, daemon=True)
    thread.start()


@socketio.on('query_ppt_progress')
def handle_query_ppt_progress():
    emit('ppt_progress', {
        'process': ppt_generation_state['process'],
        'status': ppt_generation_state['status'],
        'error': ppt_generation_state['error']
    })


@app.route('/download_ppt')
def download_ppt():
    try:
        for p in [Path('analysis_report.pptx'), Path.cwd() / 'analysis_report.pptx', PROJECT_ROOT / 'analysis_report.pptx']:
            if p.exists():
                return send_file(
                    str(p.absolute()), as_attachment=True,
                    download_name='\u5546\u4e1a\u5206\u6790\u62a5\u544a.pptx',
                    mimetype='application/vnd.openxmlformats-officedocument.presentationml.presentation'
                )
        return jsonify({'error': 'PPT \u6587\u4ef6\u4e0d\u5b58\u5728'}), 404
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/download_report')
def download_report():
    global latest_report
    fmt = request.args.get('fmt', 'md')
    try:
        if not latest_report:
            return jsonify({'error': '\u6ca1\u6709\u53ef\u4e0b\u8f7d\u7684\u62a5\u544a'}), 404
        if fmt == 'word':
            try:
                from ai_multiagent_system.utils.md_to_word import md_to_word
                buf = md_to_word(latest_report)
                return send_file(
                    buf, as_attachment=True,
                    download_name='\u5546\u4e1a\u5206\u6790\u62a5\u544a.docx',
                    mimetype='application/vnd.openxmlformats-officedocument.wordprocessingml.document'
                )
            except Exception as e:
                return jsonify({'error': f'Word \u8f6c\u6362\u5931\u8d25: {str(e)}'}), 500
        else:
            from io import BytesIO
            buf = BytesIO(latest_report.encode('utf-8'))
            buf.seek(0)
            return send_file(buf, as_attachment=True, download_name='\u5546\u4e1a\u5206\u6790\u62a5\u544a.md', mimetype='text/markdown')
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/check_index')
def check_index():
    try:
        from ai_multiagent_system.rag.vector_store import get_system_count, get_user_count
        sys_count = get_system_count()
        usr_count = get_user_count()
        total = sys_count + usr_count
        if total > 0:
            return jsonify({
                'status': 'ok',
                'doc_count': total,
                'system_count': sys_count,
                'user_count': usr_count,
            })
        return jsonify({'status': 'not_found', 'doc_count': 0, 'system_count': 0, 'user_count': 0})
    except Exception:
        return jsonify({'status': 'not_found', 'doc_count': 0, 'system_count': 0, 'user_count': 0})


@app.route('/rag/user/list')
def rag_user_list():
    """列出用户知识库中所有已上传的文件"""
    try:
        from ai_multiagent_system.rag.vector_store import list_user_sources, get_user_count
        sources = list_user_sources()
        return jsonify({
            'ok': True,
            'sources': sources,
            'total_chunks': get_user_count(),
        })
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@app.route('/rag/user/delete', methods=['POST'])
def rag_user_delete():
    """从用户知识库中删除指定来源文件"""
    try:
        data = request.get_json(force=True)
        source_name = (data or {}).get('source', '').strip()
        if not source_name:
            return jsonify({'ok': False, 'error': '缺少 source 参数'}), 400
        from ai_multiagent_system.rag.vector_store import remove_user_documents_by_source, get_user_count
        found = remove_user_documents_by_source(source_name)
        # 同时删除物理文件（如果存在）
        fpath = UPLOAD_DIR / source_name
        if fpath.exists():
            fpath.unlink(missing_ok=True)
        return jsonify({
            'ok': True,
            'found': found,
            'remaining_chunks': get_user_count(),
        })
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@app.route('/rag/user/clear', methods=['POST'])
def rag_user_clear():
    """清空用户知识库（不影响系统内置知识库）"""
    try:
        from ai_multiagent_system.rag.vector_store import clear_user_collection
        clear_user_collection()
        # 同时清空上传目录中的文件
        deleted_files = []
        for f in UPLOAD_DIR.iterdir():
            try:
                f.unlink()
                deleted_files.append(f.name)
            except Exception:
                pass
        return jsonify({
            'ok': True,
            'message': '用户知识库已清空',
            'deleted_files': deleted_files,
        })
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


if __name__ == '__main__':
    print("=" * 50)
    print("AI \u591a\u667a\u80fd\u4f53\u5546\u4e1a\u51b3\u7b56\u7cfb\u7edf V5.0")
    print("=" * 50)
    print("\u8bbf\u95ee\u5730\u5740: http://localhost:5000")
    host = os.getenv("FLASK_RUN_HOST", "127.0.0.1")
    port = int(os.getenv("FLASK_RUN_PORT", "5000"))
    socketio.run(app, host=host, port=port, debug=False, allow_unsafe_werkzeug=True) 
