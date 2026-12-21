import os
import sys
import json
import email
from email import policy
from email.parser import BytesParser, BytesHeaderParser
from email.utils import parsedate_to_datetime
import mimetypes
import hashlib
import re
import socket
import threading
import time
import math
import concurrent.futures
import webbrowser
import subprocess
import shutil
import multiprocessing
import base64
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict, Any

# Suporte a compilação sem console (--noconsole): garantir que stdout e stderr sejam graváveis
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8", errors="ignore")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8", errors="ignore")

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse, FileResponse, StreamingResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import io

# Suporte opcional a arquivos .msg do Outlook
try:
    import extract_msg
    HAS_EXTRACT_MSG = True
except ImportError:
    HAS_EXTRACT_MSG = False

# =====================================================================
# CONFIGURAÇÕES DE DIRETÓRIOS ROBUSTAS (PyInstaller & Desenvolvimento)
# =====================================================================

# Diretório base dos recursos empacotados (HTML, CSS, JS)
if getattr(sys, "frozen", False):
    # PyInstaller extrai arquivos em _MEIPASS
    if hasattr(sys, "_MEIPASS"):
        BUNDLE_DIR = Path(sys._MEIPASS).resolve()
    else:
        BUNDLE_DIR = Path(sys.executable).resolve().parent
    EXE_DIR = Path(sys.executable).resolve().parent
else:
    BUNDLE_DIR = Path(__file__).resolve().parent
    EXE_DIR = BUNDLE_DIR

# Diretório de dados mutáveis (config.json, state.json, logs)
# Se instalado em C:\Program Files, usamos %LOCALAPPDATA%\MailVaultViewer para evitar PermissionError
def get_user_data_dir() -> Path:
    if getattr(sys, "frozen", False):
        local_appdata = os.environ.get("LOCALAPPDATA")
        if local_appdata:
            p = Path(local_appdata) / "MailVaultViewer"
            p.mkdir(parents=True, exist_ok=True)
            return p
    return EXE_DIR

DATA_DIR = get_user_data_dir()
CONFIG_FILE = DATA_DIR / "config.json"
STATE_FILE = DATA_DIR / "state.json"
LOG_FILE = DATA_DIR / "mailvault_viewer.log"

STATIC_DIR = BUNDLE_DIR / "static"
DEFAULT_EMAILS_DIR = DATA_DIR / "emails"

# Inicializar aplicação FastAPI
app = FastAPI(
    title="MailVault Viewer - Leitor Offline de E-mails",
    description="Visualizador e leitor de e-mails offline (.eml e .msg) com indexação local rápida",
    version="2.2.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Montar pasta de arquivos estáticos com fallback seguro
if STATIC_DIR.exists() and STATIC_DIR.is_dir():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


def log_debug(msg: str):
    """Escreve logs em arquivo para diagnóstico caso rode sem console."""
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {msg}\n")
    except Exception:
        pass


def get_current_directory() -> Path:
    """Recupera o diretório configurado pelo usuário ou o padrão."""
    if CONFIG_FILE.exists():
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                custom_path = data.get("current_directory")
                if custom_path:
                    p = Path(custom_path).resolve()
                    if p.exists() and p.is_dir():
                        return p
        except Exception as e:
            log_debug(f"Erro ao ler config.json: {e}")
    
    DEFAULT_EMAILS_DIR.mkdir(parents=True, exist_ok=True)
    return DEFAULT_EMAILS_DIR.resolve()


def set_current_directory(new_path_str: str) -> Path:
    """Define e persiste um novo diretório de leitura."""
    p = Path(new_path_str.strip()).resolve()
    if not p.exists() or not p.is_dir():
        raise HTTPException(
            status_code=400,
            detail=f"O caminho informado não existe ou não é uma pasta válida: {new_path_str}"
        )
    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump({"current_directory": str(p)}, f, ensure_ascii=False, indent=2)
    except Exception as e:
        log_debug(f"Erro ao salvar config.json: {e}")
    return p


def load_state() -> Dict[str, Any]:
    """Carrega estado leve de leitura e favoritos."""
    if STATE_FILE.exists():
        try:
            with open(STATE_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            log_debug(f"Erro ao carregar state.json: {e}")
    return {"read": {}, "favorites": {}}


def save_state(state: Dict[str, Any]):
    """Salva estado leve de leitura."""
    try:
        with open(STATE_FILE, "w", encoding="utf-8") as f:
            json.dump(state, f, ensure_ascii=False, indent=2)
    except Exception as e:
        log_debug(f"Erro ao salvar state.json: {e}")


def clean_html_preview(html_content: str, max_length: int = 150) -> str:
    """Extrai texto limpo de conteúdo HTML para exibição no card de prévia."""
    if not html_content:
        return ""
    text = re.sub(r"<style.*?</style>", "", html_content, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r"<script.*?</script>", "", text, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return (text[:max_length] + "...") if len(text) > max_length else text


def parse_email_address(raw_address: str) -> tuple[str, str]:
    """Extrai nome e endereço de e-mail de strings como 'Nome <email@exemplo.com>'."""
    if not raw_address:
        return ("Desconhecido", "")
    match = re.match(r'^(.*?)\s*<([^>]+)>$', raw_address.strip())
    if match:
        name = match.group(1).strip(' "\'')
        address = match.group(2).strip()
        return (name or address, address)
    return (raw_address.strip(), raw_address.strip())


def format_file_size(bytes_num: int) -> str:
    """Formata bytes em KB, MB, etc."""
    for unit in ['B', 'KB', 'MB', 'GB']:
        if bytes_num < 1024.0:
            return f"{bytes_num:.1f} {unit}"
        bytes_num /= 1024.0
    return f"{bytes_num:.1f} TB"


def generate_email_id(file_path: Path, root_dir: Path) -> str:
    """Gera um ID único determinístico baseado no caminho do arquivo."""
    try:
        rel = file_path.relative_to(root_dir).as_posix()
    except ValueError:
        rel = file_path.as_posix()
    return hashlib.md5(rel.encode("utf-8")).hexdigest()


def scan_email_files(root_dir: Path) -> List[Dict[str, Any]]:
    """Função legada de compatibilidade: retorna lista leve de arquivos descobertos."""
    raw = discover_email_files(root_dir)
    return [
        {
            "path": item[0],
            "folder_name": item[1],
            "id": hashlib.md5(item[0].relative_to(root_dir).as_posix().encode("utf-8")).hexdigest()
        }
        for item in raw
    ]


# =====================================================================
# SISTEMA DE INDEXAÇÃO ULTRARRÁPIDA, THREADPOOL E CACHE LOCAL
# =====================================================================

INDEXING_PROGRESS = {
    "is_indexing": False,
    "total": 0,
    "processed": 0,
    "percentage": 0.0,
    "current_file": "",
    "eta_seconds": 0.0,
    "eta_formatted": "",
    "speed_fps": 0.0,
    "elapsed_seconds": 0.0,
    "start_time": 0.0,
    "completed": False,
    "root_dir": ""
}
INDEX_LOCK = threading.Lock()
GLOBAL_INDEX: Dict[str, Any] = {
    "root_dir": "",
    "items": [],
    "by_id": {},
    "folders": {},
    "years": [],
    "total_files": 0,
    "is_ready": False
}


def get_cache_file(root_dir: Path) -> Path:
    """Retorna o caminho do arquivo de cache (.mailvault_index.json)."""
    root_dir = Path(root_dir).resolve()
    local_cache = root_dir / ".mailvault_index.json"
    try:
        if local_cache.exists():
            return local_cache
        test_file = root_dir / ".mailvault_test_perm"
        with open(test_file, "w", encoding="utf-8") as f:
            f.write("1")
        test_file.unlink(missing_ok=True)
        return local_cache
    except Exception:
        indexes_dir = DATA_DIR / "indexes"
        indexes_dir.mkdir(parents=True, exist_ok=True)
        h = hashlib.md5(str(root_dir).encode("utf-8")).hexdigest()
        return indexes_dir / f"index_{h}.json"


def discover_email_files(root_dir: Path) -> List[tuple[Path, str, os.stat_result]]:
    """Varre a pasta configurada recursivamente usando os.walk (extremamente rápido no Windows)."""
    root_dir = Path(root_dir).resolve()
    found = []
    if not root_dir.exists() or not root_dir.is_dir():
        return found

    root_str = str(root_dir)
    try:
        for dirpath, _, filenames in os.walk(root_str):
            for fn in filenames:
                ext = os.path.splitext(fn)[1].lower()
                if ext in (".eml", ".msg"):
                    full_p = Path(dirpath) / fn
                    try:
                        st = full_p.stat()
                        try:
                            rel_folder = Path(dirpath).relative_to(root_dir).as_posix()
                            if rel_folder == ".":
                                rel_folder = "Raiz"
                        except ValueError:
                            rel_folder = "Raiz"
                        found.append((full_p, rel_folder, st))
                    except Exception:
                        pass
    except Exception as e:
        log_debug(f"Erro em discover_email_files: {e}")
    return found


def normalize_email_datetime(dt_or_str: Any, fallback_timestamp: float) -> tuple:
    """Normaliza data e hora do e-mail para fuso horário local e gera formato 'YYYY-MM-DD HH:MM:SS' e timestamp Unix."""
    try:
        dt = None
        if isinstance(dt_or_str, str) and dt_or_str.strip():
            try:
                dt = parsedate_to_datetime(dt_or_str.strip())
            except Exception:
                pass
        elif isinstance(dt_or_str, datetime):
            dt = dt_or_str

        if dt:
            # Se possui informação de fuso horário, converte para o fuso local da máquina
            if dt.tzinfo is not None:
                dt_local = dt.astimezone()
            else:
                dt_local = dt
            ts = dt_local.timestamp()
            iso_str = dt_local.strftime("%Y-%m-%d %H:%M:%S")
            return iso_str, ts
    except Exception as e:
        log_debug(f"Erro ao normalizar datetime {dt_or_str}: {e}")

    try:
        fallback_dt = datetime.fromtimestamp(fallback_timestamp)
        return fallback_dt.strftime("%Y-%m-%d %H:%M:%S"), fallback_timestamp
    except Exception:
        now_dt = datetime.now()
        return now_dt.strftime("%Y-%m-%d %H:%M:%S"), time.time()


def parse_eml_headers_fast(file_path: Path, stat_info: os.stat_result) -> Dict[str, Any]:
    """Lê apenas os primeiros KB do arquivo .eml para extrair cabeçalhos em microssegundos."""
    try:
        with open(file_path, "rb") as f:
            chunk = f.read(65536)  # 64 KB é suficiente para todos os cabeçalhos

        msg = BytesHeaderParser(policy=policy.default).parsebytes(chunk)
        subject = msg.get("subject") or "(Sem assunto)"
        from_raw = msg.get("from", "")
        from_name, from_email = parse_email_address(from_raw)
        to_raw = msg.get("to", "")
        to_name, to_email = parse_email_address(to_raw)

        date_str = msg.get("date", "")
        date_iso, date_ts = normalize_email_datetime(date_str, stat_info.st_mtime)

        # Detecção rápida de anexo via cabeçalhos e mime
        ct = (msg.get("content-type") or "").lower()
        cd = (msg.get("content-disposition") or "").lower()
        has_attachments = "multipart/mixed" in ct or "attachment" in cd or b"filename=" in chunk.lower()

        # Extração de prévia simples dos primeiros bytes pós-cabeçalho
        preview = ""
        sep_idx = chunk.find(b"\r\n\r\n")
        if sep_idx == -1:
            sep_idx = chunk.find(b"\n\n")
        if sep_idx != -1:
            raw_body_snippet = chunk[sep_idx + 4:sep_idx + 1024]
            try:
                text_snippet = raw_body_snippet.decode("utf-8", errors="ignore")
                preview = clean_html_preview(text_snippet, max_length=120)
            except Exception:
                pass
        if not preview:
            preview = str(subject)

        return {
            "subject": str(subject),
            "from_raw": str(from_raw),
            "from_name": str(from_name),
            "from_email": str(from_email),
            "to_raw": str(to_raw),
            "to_name": str(to_name),
            "to_email": str(to_email),
            "date_iso": date_iso,
            "date_timestamp": date_ts,
            "preview": preview,
            "has_attachments": has_attachments,
            "size_bytes": stat_info.st_size,
            "file_type": "EML"
        }
    except Exception as e:
        log_debug(f"Falha ao ler cabeçalhos rápidos de {file_path.name}: {e}")
        fallback_iso, fallback_ts = normalize_email_datetime(None, stat_info.st_mtime)
        return {
            "subject": file_path.stem or "(Sem assunto)",
            "from_raw": "Desconhecido",
            "from_name": "Desconhecido",
            "from_email": "",
            "to_raw": "",
            "to_name": "",
            "to_email": "",
            "date_iso": fallback_iso,
            "date_timestamp": fallback_ts,
            "preview": file_path.name,
            "has_attachments": False,
            "size_bytes": stat_info.st_size,
            "file_type": "EML"
        }


def parse_msg_headers_fast(file_path: Path, stat_info: os.stat_result) -> Dict[str, Any]:
    """Extrai metadados essenciais de arquivo .msg sem ler payloads pesados de corpo/anexos."""
    fallback_iso, fallback_ts = normalize_email_datetime(None, stat_info.st_mtime)
    if not HAS_EXTRACT_MSG:
        return {
            "subject": f"[Outlook MSG] {file_path.name}",
            "from_raw": "Outlook Msg",
            "from_name": "Outlook Msg",
            "from_email": "",
            "to_raw": "",
            "to_name": "",
            "to_email": "",
            "date_iso": fallback_iso,
            "date_timestamp": fallback_ts,
            "preview": "Arquivo .msg do Outlook",
            "has_attachments": False,
            "size_bytes": stat_info.st_size,
            "file_type": "MSG"
        }
    try:
        msg = extract_msg.Message(str(file_path), delay=True)
        subject = msg.subject or "(Sem assunto)"
        from_name, from_email = parse_email_address(msg.sender or "")
        to_name, to_email = parse_email_address(msg.to or "")
        date_iso, date_ts = normalize_email_datetime(msg.date, stat_info.st_mtime)

        has_att = bool(getattr(msg, "attachments", []))
        return {
            "subject": subject,
            "from_raw": msg.sender or "",
            "from_name": from_name,
            "from_email": from_email,
            "to_raw": msg.to or "",
            "to_name": to_name,
            "to_email": to_email,
            "date_iso": date_iso,
            "date_timestamp": date_ts,
            "preview": subject,
            "has_attachments": has_att,
            "size_bytes": stat_info.st_size,
            "file_type": "MSG"
        }
    except Exception as e:
        log_debug(f"Erro em parse_msg_headers_fast para {file_path}: {e}")
        return {
            "subject": file_path.name,
            "from_raw": "Desconhecido",
            "from_name": "Desconhecido",
            "from_email": "",
            "to_raw": "",
            "to_name": "",
            "to_email": "",
            "date_iso": fallback_iso,
            "date_timestamp": fallback_ts,
            "preview": file_path.name,
            "has_attachments": False,
            "size_bytes": stat_info.st_size,
            "file_type": "MSG"
        }


def run_indexing(root_dir: Path, force_refresh: bool = False):
    """Executa indexação rápida com ThreadPoolExecutor e salva em cache."""
    global INDEXING_PROGRESS, GLOBAL_INDEX

    root_dir = Path(root_dir).resolve()

    with INDEX_LOCK:
        if INDEXING_PROGRESS["is_indexing"] and INDEXING_PROGRESS["root_dir"] == str(root_dir):
            return
        INDEXING_PROGRESS["is_indexing"] = True
        INDEXING_PROGRESS["completed"] = False
        INDEXING_PROGRESS["root_dir"] = str(root_dir)
        INDEXING_PROGRESS["start_time"] = time.time()
        INDEXING_PROGRESS["processed"] = 0
        INDEXING_PROGRESS["total"] = 0
        INDEXING_PROGRESS["percentage"] = 0.0
        INDEXING_PROGRESS["current_file"] = "Descobrindo arquivos..."
        INDEXING_PROGRESS["eta_formatted"] = "Calculando..."

    raw_files = discover_email_files(root_dir)
    total_found = len(raw_files)

    cache_file = get_cache_file(root_dir)
    cached_map: Dict[str, Dict[str, Any]] = {}

    if not force_refresh and cache_file.exists():
        try:
            with open(cache_file, "r", encoding="utf-8") as f:
                cdata = json.load(f)
                for it in cdata.get("items", []):
                    cached_map[it.get("rel_path", "")] = it
        except Exception as e:
            log_debug(f"Cache inacessível ou corrompido: {e}")

    files_to_parse = []
    final_items = []

    for file_path, rel_folder, stat_info in raw_files:
        try:
            rel_path = file_path.relative_to(root_dir).as_posix()
        except ValueError:
            rel_path = file_path.as_posix()

        cached_item = cached_map.get(rel_path)
        if (
            cached_item and
            abs(cached_item.get("mtime", 0) - stat_info.st_mtime) < 1.0 and
            cached_item.get("size_bytes", 0) == stat_info.st_size
        ):
            # Garante formato padronizado 'YYYY-MM-DD HH:MM:SS' mesmo em caches de versões anteriores
            if "date_timestamp" in cached_item:
                ts = cached_item["date_timestamp"]
                iso = cached_item.get("date_iso", "")
                if not iso or "T" in iso:
                    cached_item["date_iso"] = datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M:%S")
            final_items.append(cached_item)
        else:
            files_to_parse.append((file_path, rel_path, rel_folder, stat_info))

    with INDEX_LOCK:
        INDEXING_PROGRESS["total"] = total_found
        INDEXING_PROGRESS["processed"] = len(final_items)
        if total_found > 0:
            INDEXING_PROGRESS["percentage"] = (len(final_items) / total_found) * 100.0

    if files_to_parse:
        start_t = time.time()
        max_workers = min(32, (os.cpu_count() or 4) * 4)

        def parse_single(args):
            fp, rp, rf, st = args
            eid = hashlib.md5(rp.encode("utf-8")).hexdigest()
            ext = fp.suffix.lower()
            if ext == ".eml":
                parsed = parse_eml_headers_fast(fp, st)
            else:
                parsed = parse_msg_headers_fast(fp, st)

            return {
                "id": eid,
                "rel_path": rp,
                "folder": rf,
                "filename": fp.name,
                "mtime": st.st_mtime,
                **parsed
            }

        with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
            future_to_file = {executor.submit(parse_single, item): item for item in files_to_parse}

            for future in concurrent.futures.as_completed(future_to_file):
                try:
                    res = future.result()
                    final_items.append(res)
                except Exception as e:
                    log_debug(f"Erro ao processar item: {e}")

                with INDEX_LOCK:
                    INDEXING_PROGRESS["processed"] += 1
                    proc = INDEXING_PROGRESS["processed"]
                    tot = INDEXING_PROGRESS["total"]
                    pct = (proc / tot * 100.0) if tot > 0 else 100.0
                    INDEXING_PROGRESS["percentage"] = min(100.0, pct)

                    elapsed = time.time() - start_t
                    INDEXING_PROGRESS["elapsed_seconds"] = elapsed
                    if elapsed > 0.3:
                        parsed_count = proc - (total_found - len(files_to_parse))
                        speed = parsed_count / elapsed if elapsed > 0 else 0
                        INDEXING_PROGRESS["speed_fps"] = speed
                        remaining = tot - proc
                        eta = (remaining / speed) if speed > 0 else 0
                        INDEXING_PROGRESS["eta_seconds"] = eta
                        if eta < 60:
                            INDEXING_PROGRESS["eta_formatted"] = f"~{int(eta)}s restantes"
                        else:
                            INDEXING_PROGRESS["eta_formatted"] = f"~{int(eta // 60)}m {int(eta % 60):02d}s restantes"
                    else:
                        INDEXING_PROGRESS["eta_formatted"] = "Calculando..."

    final_items.sort(key=lambda x: x.get("date_timestamp", 0), reverse=True)

    by_id = {it["id"]: it for it in final_items}
    folder_counts: Dict[str, int] = {}
    years_set = set()
    for it in final_items:
        f = it["folder"]
        folder_counts[f] = folder_counts.get(f, 0) + 1
        iso = it.get("date_iso", "")
        if len(iso) >= 4 and iso[:4].isdigit():
            years_set.add(int(iso[:4]))
    years_list = sorted(list(years_set), reverse=True)

    with INDEX_LOCK:
        GLOBAL_INDEX["root_dir"] = str(root_dir)
        GLOBAL_INDEX["items"] = final_items
        GLOBAL_INDEX["by_id"] = by_id
        GLOBAL_INDEX["folders"] = folder_counts
        GLOBAL_INDEX["years"] = years_list
        GLOBAL_INDEX["total_files"] = len(final_items)
        GLOBAL_INDEX["is_ready"] = True

        INDEXING_PROGRESS["is_indexing"] = False
        INDEXING_PROGRESS["completed"] = True
        INDEXING_PROGRESS["percentage"] = 100.0
        INDEXING_PROGRESS["eta_formatted"] = "Concluído"
        INDEXING_PROGRESS["current_file"] = ""

    try:
        cache_data = {
            "version": 2,
            "root_dir": str(root_dir),
            "updated_at": datetime.now().isoformat(),
            "items": final_items
        }
        with open(cache_file, "w", encoding="utf-8") as f:
            json.dump(cache_data, f, ensure_ascii=False)
        log_debug(f"Cache salvo com sucesso em: {cache_file} ({len(final_items)} itens)")
    except Exception as e:
        log_debug(f"Erro ao salvar cache em {cache_file}: {e}")


def replace_cid_in_html(html: str, cid_map: Dict[str, str]) -> str:
    """Substitui referências a imagens embutidas (cid:...) por Data URIs base64 no HTML."""
    if not html or not cid_map:
        return html

    def _repl_src(match):
        raw_cid = match.group(2).strip("<>'\" \t\r\n")
        target = cid_map.get(raw_cid) or cid_map.get(raw_cid.lower())
        if not target and "@" in raw_cid:
            short = raw_cid.split("@")[0]
            target = cid_map.get(short) or cid_map.get(short.lower())
        if target:
            return f'src="{target}"'
        return match.group(0)

    pattern = re.compile(r'src=(["\']?)cid:([^"\'\s>]+)(["\']?)', re.IGNORECASE)
    html = pattern.sub(_repl_src, html)

    def _repl_bg(match):
        raw_cid = match.group(2).strip("<>'\" \t\r\n")
        target = cid_map.get(raw_cid) or cid_map.get(raw_cid.lower())
        if not target and "@" in raw_cid:
            short = raw_cid.split("@")[0]
            target = cid_map.get(short) or cid_map.get(short.lower())
        if target:
            return f'background="{target}"'
        return match.group(0)

    bg_pattern = re.compile(r'background=(["\']?)cid:([^"\'\s>]+)(["\']?)', re.IGNORECASE)
    html = bg_pattern.sub(_repl_bg, html)

    def _repl_url(match):
        raw_cid = match.group(2).strip("<>'\" \t\r\n")
        target = cid_map.get(raw_cid) or cid_map.get(raw_cid.lower())
        if not target and "@" in raw_cid:
            short = raw_cid.split("@")[0]
            target = cid_map.get(short) or cid_map.get(short.lower())
        if target:
            return f'url("{target}")'
        return match.group(0)

    url_pattern = re.compile(r'url\((["\']?)cid:([^)]+)\1\)', re.IGNORECASE)
    html = url_pattern.sub(_repl_url, html)

    return html


def parse_eml_file(file_path: Path) -> Dict[str, Any]:
    """Decodifica arquivos de e-mail padrão RFC .eml."""
    with open(file_path, "rb") as f:
        msg = BytesParser(policy=policy.default).parse(f)

    subject = msg.get("subject") or "(Sem assunto)"
    raw_from = msg.get("from", "")
    from_name, from_email = parse_email_address(raw_from)
    raw_to = msg.get("to", "")
    to_name, to_email = parse_email_address(raw_to)
    cc = msg.get("cc", "")
    date_str = msg.get("date", "")
    date_iso, date_ts = normalize_email_datetime(date_str, file_path.stat().st_mtime)

    body_html = ""
    body_plain = ""
    
    try:
        html_part = msg.get_body(preferencelist=("html",))
        if html_part:
            body_html = html_part.get_content()
    except Exception:
        pass

    try:
        plain_part = msg.get_body(preferencelist=("plain",))
        if plain_part:
            body_plain = plain_part.get_content()
    except Exception:
        pass

    # Fallback para mensagens com estrutura MIME personalizada
    if not body_html or not body_plain:
        try:
            for part in msg.walk():
                ctype = part.get_content_type()
                if not body_html and ctype == "text/html":
                    payload = part.get_payload(decode=True)
                    if payload:
                        charset = part.get_content_charset() or "utf-8"
                        try:
                            body_html = payload.decode(charset, errors="replace")
                        except Exception:
                            body_html = payload.decode("latin1", errors="replace")
                elif not body_plain and ctype == "text/plain":
                    payload = part.get_payload(decode=True)
                    if payload:
                        charset = part.get_content_charset() or "utf-8"
                        try:
                            body_plain = payload.decode(charset, errors="replace")
                        except Exception:
                            body_plain = payload.decode("latin1", errors="replace")
        except Exception:
            pass

    # Mapear imagens inline com Content-ID (cid:) para Data URI base64
    cid_map = {}
    try:
        for part in msg.walk():
            cid = part.get("content-id") or part.get("Content-ID")
            filename = part.get_filename()
            ctype = part.get_content_type()
            if cid or (ctype and ctype.startswith("image/")):
                payload = part.get_payload(decode=True)
                if payload:
                    mtype = ctype if (ctype and "/" in ctype and ctype != "application/octet-stream") else (mimetypes.guess_type(filename or "")[0] or "image/png")
                    b64_str = base64.b64encode(payload).decode("ascii")
                    data_uri = f"data:{mtype};base64,{b64_str}"
                    if cid:
                        clean_cid = cid.strip("<>'\" \t\r\n")
                        cid_map[clean_cid] = data_uri
                        cid_map[clean_cid.lower()] = data_uri
                        if "@" in clean_cid:
                            cid_map[clean_cid.split("@")[0]] = data_uri
                            cid_map[clean_cid.split("@")[0].lower()] = data_uri
                    if filename:
                        clean_fn = filename.strip("<>'\" \t\r\n")
                        cid_map[clean_fn] = data_uri
                        cid_map[clean_fn.lower()] = data_uri
    except Exception as e:
        log_debug(f"Erro ao extrair cid map do EML {file_path}: {e}")

    if body_html and cid_map:
        body_html = replace_cid_in_html(body_html, cid_map)

    attachments = []
    att_idx = 0
    try:
        for part in msg.iter_attachments():
            filename = part.get_filename() or f"anexo_{att_idx + 1}"
            content_type = part.get_content_type()
            payload = part.get_payload(decode=True)
            size = len(payload) if payload else 0
            attachments.append({
                "index": att_idx,
                "filename": filename,
                "content_type": content_type,
                "size": size,
                "size_formatted": format_file_size(size)
            })
            att_idx += 1
    except Exception:
        pass

    preview = clean_html_preview(body_plain or body_html or "")

    return {
        "subject": subject,
        "from_raw": raw_from,
        "from_name": from_name,
        "from_email": from_email,
        "to_raw": raw_to,
        "to_name": to_name,
        "to_email": to_email,
        "cc": cc,
        "date_iso": date_iso,
        "date_timestamp": date_ts,
        "body_html": body_html,
        "body_plain": body_plain,
        "preview": preview,
        "attachments": attachments,
        "has_attachments": len(attachments) > 0,
        "size_bytes": file_path.stat().st_size
    }


def parse_msg_file(file_path: Path) -> Dict[str, Any]:
    """Decodifica arquivos .msg do Outlook se extract_msg estiver instalado."""
    if not HAS_EXTRACT_MSG:
        return {
            "subject": f"[Outlook MSG] {file_path.name}",
            "from_raw": "Outlook Msg",
            "from_name": "Arquivo Outlook",
            "from_email": "",
            "to_raw": "",
            "to_name": "",
            "to_email": "",
            "cc": "",
            "date_iso": datetime.fromtimestamp(file_path.stat().st_mtime).isoformat(),
            "date_timestamp": file_path.stat().st_mtime,
            "body_html": "<div style='padding:20px; color:#b91c1c;'>Instale o pacote <code>extract-msg</code> para visualizar mensagens .msg</div>",
            "body_plain": "Instale o pacote extract-msg para visualizar mensagens .msg",
            "preview": "Arquivo .msg do Outlook",
            "attachments": [],
            "has_attachments": False,
            "size_bytes": file_path.stat().st_size
        }

    try:
        msg = extract_msg.Message(str(file_path))
        subject = msg.subject or "(Sem assunto)"
        from_name, from_email = parse_email_address(msg.sender or "")
        to_name, to_email = parse_email_address(msg.to or "")
        date_iso, date_ts = normalize_email_datetime(msg.date, file_path.stat().st_mtime)

        body_plain = msg.body or ""
        body_html = msg.htmlBody
        if isinstance(body_html, bytes):
            try:
                body_html = body_html.decode("utf-8", errors="replace")
            except Exception:
                body_html = ""

        # Mapear imagens inline com CID nos anexos do MSG
        cid_map = {}
        for att in msg.attachments:
            try:
                cid = getattr(att, "cid", None) or getattr(att, "contentId", None)
                name = getattr(att, "longFilename", None) or getattr(att, "shortFilename", None) or getattr(att, "name", None)
                data = getattr(att, "data", b"")
                mimetype = getattr(att, "mimetype", None) or (mimetypes.guess_type(name or "")[0] if name else None) or "image/png"
                if data and (cid or (mimetype and mimetype.startswith("image/"))):
                    b64_str = base64.b64encode(data).decode("ascii")
                    data_uri = f"data:{mimetype};base64,{b64_str}"
                    if cid:
                        clean_cid = str(cid).strip("<>'\" \t\r\n")
                        cid_map[clean_cid] = data_uri
                        cid_map[clean_cid.lower()] = data_uri
                        if "@" in clean_cid:
                            cid_map[clean_cid.split("@")[0]] = data_uri
                            cid_map[clean_cid.split("@")[0].lower()] = data_uri
                    if name:
                        clean_fn = str(name).strip("<>'\" \t\r\n")
                        cid_map[clean_fn] = data_uri
                        cid_map[clean_fn.lower()] = data_uri
            except Exception as e:
                log_debug(f"Erro ao extrair anexo inline msg: {e}")

        if body_html and cid_map:
            body_html = replace_cid_in_html(body_html, cid_map)

        attachments = []
        for idx, att in enumerate(msg.attachments):
            name = getattr(att, "longFilename", None) or getattr(att, "shortFilename", None) or f"anexo_{idx+1}"
            data = getattr(att, "data", b"")
            size = len(data) if data else 0
            attachments.append({
                "index": idx,
                "filename": name,
                "content_type": mimetypes.guess_type(name)[0] or "application/octet-stream",
                "size": size,
                "size_formatted": format_file_size(size)
            })

        preview = clean_html_preview(body_plain or body_html or "")

        return {
            "subject": subject,
            "from_raw": msg.sender or "",
            "from_name": from_name,
            "from_email": from_email,
            "to_raw": msg.to or "",
            "to_name": to_name,
            "to_email": to_email,
            "cc": msg.cc or "",
            "date_iso": date_iso,
            "date_timestamp": date_ts,
            "body_html": body_html or "",
            "body_plain": body_plain or "",
            "preview": preview,
            "attachments": attachments,
            "has_attachments": len(attachments) > 0,
            "size_bytes": file_path.stat().st_size
        }
    except Exception as e:
        log_debug(f"Erro ao processar MSG {file_path}: {e}")
        return {
            "subject": f"[Erro na leitura] {file_path.name}",
            "from_raw": "Desconhecido",
            "from_name": "Desconhecido",
            "from_email": "",
            "to_raw": "",
            "to_name": "",
            "to_email": "",
            "cc": "",
            "date_iso": datetime.fromtimestamp(file_path.stat().st_mtime).isoformat(),
            "date_timestamp": file_path.stat().st_mtime,
            "body_html": f"<p>Não foi possível decodificar este arquivo MSG: {e}</p>",
            "body_plain": f"Erro na leitura: {e}",
            "preview": "Falha na leitura do arquivo MSG",
            "attachments": [],
            "has_attachments": False,
            "size_bytes": file_path.stat().st_size
        }


# =====================================================================
# ROTAS DA API REST
# =====================================================================

class DirectoryUpdateRequest(BaseModel):
    path: str


@app.get("/api/progress")
@app.get("/progresso")
def get_indexing_progress():
    """Retorna status e porcentagem em tempo real da indexação em segundo plano."""
    with INDEX_LOCK:
        return dict(INDEXING_PROGRESS)


@app.get("/api/directory")
def get_directory_info():
    """Retorna detalhes da pasta atualmente configurada."""
    current_dir = get_current_directory().resolve()

    with INDEX_LOCK:
        needs_start = (GLOBAL_INDEX["root_dir"] != str(current_dir) and not INDEXING_PROGRESS["is_indexing"])

    if needs_start:
        threading.Thread(target=run_indexing, args=(current_dir,), daemon=True).start()

    with INDEX_LOCK:
        is_ready = GLOBAL_INDEX["is_ready"] and GLOBAL_INDEX["root_dir"] == str(current_dir)
        total = GLOBAL_INDEX["total_files"] if is_ready else INDEXING_PROGRESS["total"]
        fcounts = GLOBAL_INDEX["folders"] if is_ready else {}
        is_indexing = INDEXING_PROGRESS["is_indexing"]

    return {
        "path": str(current_dir),
        "exists": current_dir.exists(),
        "total_files": total,
        "is_indexing": is_indexing,
        "folders": [{"name": k, "count": v} for k, v in sorted(fcounts.items())],
        "years": GLOBAL_INDEX.get("years", []) if is_ready else [],
        "supports_msg": HAS_EXTRACT_MSG
    }


@app.post("/api/directory/refresh")
def refresh_directory():
    """Força reindexação completa da pasta atual."""
    current_dir = get_current_directory().resolve()
    threading.Thread(target=run_indexing, args=(current_dir, True), daemon=True).start()
    return {"status": "started", "path": str(current_dir)}


@app.get("/api/select-folder-dialog")
@app.get("/selecionar-pasta")
def open_native_folder_dialog():
    """Abre o diálogo nativo do Windows (File Explorer) com foco em primeiro plano garantido."""
    try:
        import tkinter as tk
        from tkinter import filedialog

        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        root.lift()
        root.focus_force()

        initial_dir = str(get_current_directory())
        if not Path(initial_dir).exists():
            initial_dir = str(Path.home())

        folder_selected = filedialog.askdirectory(
            parent=root,
            title="MailVault Viewer - Selecione a pasta onde estão os arquivos de e-mail (.eml ou .msg)",
            initialdir=initial_dir
        )
        root.destroy()

        if folder_selected:
            normalized = str(Path(folder_selected).resolve())
            new_dir = set_current_directory(normalized)
            # Inicia indexação em segundo plano
            threading.Thread(target=run_indexing, args=(new_dir,), daemon=True).start()
            log_debug(f"Pasta selecionada via diálogo nativo: {new_dir}")
            return {
                "status": "success",
                "selected": True,
                "path": str(new_dir)
            }
        return {"status": "cancelled", "selected": False}
    except Exception as e:
        log_debug(f"Erro ao abrir seletor nativo do Windows: {e}")
        return {"status": "error", "selected": False, "detail": str(e)}


@app.post("/api/directory")
def update_directory(req: DirectoryUpdateRequest):
    """Atualiza o caminho da pasta monitorada em tempo real."""
    new_dir = set_current_directory(req.path)
    threading.Thread(target=run_indexing, args=(new_dir,), daemon=True).start()
    return {
        "status": "success",
        "path": str(new_dir)
    }


@app.get("/api/emails")
def list_emails(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=500),
    folder: Optional[str] = "all",
    q: Optional[str] = None,
    search_field: Optional[str] = "all",
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    year: Optional[str] = None,
    scope: Optional[str] = "all",
    sort: str = "desc",
    unread_only: bool = False,
    has_attachment: bool = False
):
    """Lista e-mails encontrados na pasta configurada com filtros avançados por data, hora, ano e atributos."""
    current_dir = get_current_directory().resolve()

    with INDEX_LOCK:
        if GLOBAL_INDEX["root_dir"] != str(current_dir) and not INDEXING_PROGRESS["is_indexing"]:
            threading.Thread(target=run_indexing, args=(current_dir,), daemon=True).start()
        items = list(GLOBAL_INDEX["items"]) if GLOBAL_INDEX["root_dir"] == str(current_dir) else []

    state = load_state()
    read_state = state.get("read", {})
    fav_state = state.get("favorites", {})

    query = q.strip().lower() if q else None
    s_field = (search_field or "all").strip().lower()
    folder_filter = folder if (folder and folder != "all") else None
    target_year = str(year).strip() if (year and str(year).strip() not in ("all", "", "None")) else None

    # Normalização de intervalo de data e hora (Timestamp numérico de alta precisão)
    ts_from = None
    if date_from and date_from.strip():
        try:
            clean_from = date_from.strip().replace("T", " ")
            if len(clean_from) == 16:  # YYYY-MM-DD HH:MM
                clean_from += ":00"
            dt_from = datetime.fromisoformat(clean_from)
            ts_from = dt_from.timestamp()
        except Exception as e:
            log_debug(f"Erro ao parsear date_from {date_from}: {e}")

    ts_to = None
    if date_to and date_to.strip():
        try:
            clean_to = date_to.strip().replace("T", " ")
            if len(clean_to) == 16:  # YYYY-MM-DD HH:MM
                clean_to += ":59"
            elif len(clean_to) == 19 and clean_to.endswith(":00"):
                clean_to = clean_to[:-2] + "59"
            dt_to = datetime.fromisoformat(clean_to)
            ts_to = dt_to.timestamp()
        except Exception as e:
            log_debug(f"Erro ao parsear date_to {date_to}: {e}")

    # Determinação do escopo de busca:
    # Se scope == 'current': restringe obrigatoriamente à subpasta selecionada
    # Se scope == 'all': varre todas as subpastas
    # Se nenhum filtro/busca estiver ativo, mantém a navegação da subpasta selecionada na árvore lateral
    has_active_filters = bool(query or ts_from is not None or ts_to is not None or target_year or has_attachment)
    if scope == "current":
        is_scoped_folder = bool(folder_filter)
    elif scope == "all":
        is_scoped_folder = False
    else:
        is_scoped_folder = not has_active_filters and bool(folder_filter)

    filtered = []
    for item in items:
        if is_scoped_folder and folder_filter and item.get("folder") != folder_filter:
            continue

        item_ts = item.get("date_timestamp", 0)
        if ts_from is not None and item_ts < ts_from:
            continue
        if ts_to is not None and item_ts > ts_to:
            continue

        if target_year:
            item_iso = item.get("date_iso", "")
            if len(item_iso) >= 4 and item_iso[:4] != target_year:
                continue

        if has_attachment and not item.get("has_attachments", False):
            continue

        eid = item["id"]
        is_read = read_state.get(eid, False)
        is_fav = fav_state.get(eid, False)

        if unread_only and is_read:
            continue

        if query:
            if s_field == "subject":
                if query not in item.get("subject", "").lower():
                    continue
            elif s_field == "from":
                match_from = (
                    query in item.get("from_name", "").lower() or
                    query in item.get("from_email", "").lower() or
                    query in item.get("from_raw", "").lower()
                )
                if not match_from:
                    continue
            elif s_field == "to":
                match_to = (
                    query in item.get("to_name", "").lower() or
                    query in item.get("to_email", "").lower() or
                    query in item.get("to_raw", "").lower()
                )
                if not match_to:
                    continue
            elif s_field == "body":
                # Busca rápida no corpo da mensagem: primeiro checa prévia
                if query in item.get("preview", "").lower():
                    pass
                else:
                    # Varredura sob demanda nos primeiros 512 KB do arquivo físico
                    rel_p = item.get("rel_path", "")
                    matched_body = False
                    if rel_p:
                        full_fpath = current_dir / rel_p
                        if full_fpath.exists():
                            try:
                                with open(full_fpath, "rb") as bf:
                                    snippet = bf.read(524288)
                                    if query.encode("utf-8", errors="ignore") in snippet.lower():
                                        matched_body = True
                            except Exception:
                                pass
                    if not matched_body:
                        continue
            else:
                # 'all': busca geral em todos os campos indexados
                matches = (
                    query in item.get("subject", "").lower() or
                    query in item.get("from_name", "").lower() or
                    query in item.get("from_email", "").lower() or
                    query in item.get("to_name", "").lower() or
                    query in item.get("to_email", "").lower() or
                    query in item.get("date_iso", "").lower() or
                    query in item.get("filename", "").lower() or
                    query in item.get("preview", "").lower() or
                    query in item.get("folder", "").lower()
                )
                if not matches:
                    continue

        filtered.append({
            "id": eid,
            "filename": item["filename"],
            "folder": item.get("folder", "Raiz"),
            "subject": item.get("subject", "(Sem assunto)"),
            "from_name": item.get("from_name", "Desconhecido"),
            "from_email": item.get("from_email", ""),
            "to_name": item.get("to_name", ""),
            "to_email": item.get("to_email", ""),
            "date_iso": item.get("date_iso", ""),
            "date_timestamp": item.get("date_timestamp", 0),
            "preview": item.get("preview", ""),
            "has_attachments": item.get("has_attachments", False),
            "attachments_count": 1 if item.get("has_attachments", False) else 0,
            "is_read": is_read,
            "is_favorite": is_fav,
            "file_type": item.get("file_type", "EML")
        })

    if sort == "asc":
        filtered.sort(key=lambda x: x["date_timestamp"])
    else:
        filtered.sort(key=lambda x: x["date_timestamp"], reverse=True)

    total_count = len(filtered)
    total_pages = math.ceil(total_count / page_size) if total_count > 0 else 1
    start_idx = (page - 1) * page_size
    end_idx = start_idx + page_size
    paginated_items = filtered[start_idx:end_idx]

    return {
        "current_directory": str(current_dir),
        "total": total_count,
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages,
        "folder": folder,
        "query": query,
        "search_field": s_field,
        "is_global_search": not is_scoped_folder,
        "filters_applied": {
            "has_query": bool(query),
            "search_field": s_field,
            "date_from": date_from,
            "date_to": date_to,
            "year": target_year,
            "has_attachment": has_attachment,
            "scope": scope or "all"
        },
        "emails": paginated_items
    }


@app.get("/api/emails/{email_id}")
def get_email_details(email_id: str):
    """Retorna corpo HTML, texto puro e anexos da mensagem sob demanda."""
    current_dir = get_current_directory().resolve()

    with INDEX_LOCK:
        item = GLOBAL_INDEX["by_id"].get(email_id)

    if item:
        file_path = current_dir / item["rel_path"]
        folder_name = item.get("folder", "Raiz")
    else:
        raw_files = discover_email_files(current_dir)
        target = next((f for f in raw_files if hashlib.md5(f[0].relative_to(current_dir).as_posix().encode("utf-8")).hexdigest() == email_id), None)
        if not target:
            raise HTTPException(status_code=404, detail="Arquivo de e-mail não localizado no disco.")
        file_path = target[0]
        folder_name = target[1]

    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Arquivo de e-mail não existe no disco.")

    suffix = file_path.suffix.lower()
    if suffix == ".eml":
        parsed = parse_eml_file(file_path)
    elif suffix == ".msg":
        parsed = parse_msg_file(file_path)
    else:
        raise HTTPException(status_code=400, detail="Formato não suportado")

    state = load_state()
    state.setdefault("read", {})[email_id] = True
    save_state(state)

    is_fav = state.get("favorites", {}).get(email_id, False)

    return {
        "id": email_id,
        "filename": file_path.name,
        "filepath": str(file_path),
        "folder": folder_name,
        "is_read": True,
        "is_favorite": is_fav,
        **parsed
    }


@app.get("/api/emails/{email_id}/attachments/{index}")
def download_attachment(email_id: str, index: int):
    """Download direto de anexo com um clique sob demanda."""
    current_dir = get_current_directory().resolve()

    with INDEX_LOCK:
        item = GLOBAL_INDEX["by_id"].get(email_id)

    if item:
        file_path = current_dir / item["rel_path"]
    else:
        raw_files = discover_email_files(current_dir)
        target = next((f for f in raw_files if hashlib.md5(f[0].relative_to(current_dir).as_posix().encode("utf-8")).hexdigest() == email_id), None)
        if not target:
            raise HTTPException(status_code=404, detail="E-mail não encontrado.")
        file_path = target[0]

    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Arquivo não encontrado no disco.")

    suffix = file_path.suffix.lower()
    if suffix == ".eml":
        with open(file_path, "rb") as f:
            msg = BytesParser(policy=policy.default).parse(f)
        att_list = list(msg.iter_attachments())
        if index < 0 or index >= len(att_list):
            raise HTTPException(status_code=404, detail="Anexo não encontrado.")
        part = att_list[index]
        filename = part.get_filename() or f"anexo_{index + 1}"
        payload = part.get_payload(decode=True)
        content_type = part.get_content_type() or "application/octet-stream"

        return StreamingResponse(
            io.BytesIO(payload),
            media_type=content_type,
            headers={"Content-Disposition": f'attachment; filename="{filename}"'}
        )

    elif suffix == ".msg" and HAS_EXTRACT_MSG:
        msg = extract_msg.Message(str(file_path))
        if index < 0 or index >= len(msg.attachments):
            raise HTTPException(status_code=404, detail="Anexo não encontrado.")
        att = msg.attachments[index]
        name = getattr(att, "longFilename", None) or getattr(att, "shortFilename", None) or f"anexo_{index+1}"
        data = getattr(att, "data", b"")
        return StreamingResponse(
            io.BytesIO(data),
            media_type=mimetypes.guess_type(name)[0] or "application/octet-stream",
            headers={"Content-Disposition": f'attachment; filename="{name}"'}
        )

    raise HTTPException(status_code=400, detail="Não foi possível ler os anexos deste arquivo.")


@app.get("/api/emails/{email_id}/raw")
def download_raw_file(email_id: str):
    """Baixa o arquivo físico original (.eml ou .msg) armazenado em disco."""
    current_dir = get_current_directory()
    all_files = scan_email_files(current_dir)

    target_item = next((item for item in all_files if item["id"] == email_id), None)
    if not target_item:
        raise HTTPException(status_code=404, detail="Arquivo original não encontrado.")

    file_path = target_item["path"]
    return FileResponse(file_path, filename=file_path.name)


@app.post("/api/emails/{email_id}/toggle-favorite")
def toggle_favorite(email_id: str):
    """Alterna marcador de favorito/estrela."""
    state = load_state()
    fav_map = state.setdefault("favorites", {})
    fav_map[email_id] = not fav_map.get(email_id, False)
    save_state(state)
    return {"id": email_id, "is_favorite": fav_map[email_id]}


@app.get("/favicon.ico")
def get_favicon():
    """Serve o ícone personalizado como favicon no navegador."""
    ico_path = BUNDLE_DIR / "icone.ico"
    if not ico_path.exists():
        ico_path = EXE_DIR / "icone.ico"
    if ico_path.exists():
        return FileResponse(ico_path, media_type="image/x-icon")
    raise HTTPException(status_code=404, detail="Favicon não encontrado.")


@app.get("/", response_class=HTMLResponse)
def serve_index():
    """Serve a interface web do visualizador localizando index.html em qualquer ambiente."""
    # 1. Tenta dentro do BUNDLE_DIR (sys._MEIPASS no PyInstaller)
    index_file = BUNDLE_DIR / "index.html"
    if not index_file.exists():
        # 2. Tenta na pasta do executável
        index_file = EXE_DIR / "index.html"
    if not index_file.exists():
        # 3. Tenta na pasta de estáticos
        index_file = STATIC_DIR / "index.html"

    if index_file.exists():
        with open(index_file, "r", encoding="utf-8") as f:
            return f.read()
    return "<h1>MailVault Viewer: index.html não localizado.</h1>"


# =====================================================================
# INICIALIZAÇÃO BLINDADA DO APLICATIVO DESKTOP
# =====================================================================

def is_port_in_use(port: int) -> bool:
    """Verifica se a porta já está ocupada e aceitando conexões."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(0.5)
            return s.connect_ex(("127.0.0.1", port)) == 0
    except Exception:
        return False


def encontrar_porta_livre(porta_inicial: int = 18450) -> int:
    """
    Encontra uma porta TCP livre garantida em 127.0.0.1.
    Tenta primeiro uma faixa dedicada (a partir de 18450) para evitar conflitos
    com portas comuns ocupadas por outros serviços do Windows (ex: WCF/.NET, IIS na 8000).
    Se a faixa estiver ocupada, solicita uma porta efêmera livre diretamente ao Windows (porta 0).
    """
    # 1. Tenta portas na faixa preferencial (18450 até 18499)
    for porta in range(porta_inicial, porta_inicial + 50):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.bind(("127.0.0.1", porta))
                return porta
        except (OSError, socket.error):
            continue

    # 2. Fallback: solicita uma porta efêmera livre garantida ao próprio Windows
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.bind(("127.0.0.1", 0))
            return s.getsockname()[1]
    except Exception as e:
        log_debug(f"Erro ao obter porta dinâmica via SO: {e}")
        return 18450


def find_chrome_executable() -> Optional[str]:
    """Procura o executável do Google Chrome nos caminhos padrão do Windows."""
    # 1. Procura no PATH do sistema
    which_chrome = shutil.which("chrome.exe") or shutil.which("chrome")
    if which_chrome and os.path.isfile(which_chrome):
        return which_chrome

    # 2. Caminhos padrão das variáveis de ambiente do Windows
    env_vars = ["ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA", "ProgramW6432"]
    for var in env_vars:
        base = os.environ.get(var)
        if base:
            candidate = os.path.join(base, "Google", "Chrome", "Application", "chrome.exe")
            if os.path.isfile(candidate):
                return candidate

    # 3. Fallbacks comuns em drives padrão
    fallbacks = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    ]
    for f in fallbacks:
        if os.path.isfile(f):
            return f

    return None


def find_firefox_executable() -> Optional[str]:
    """Procura o executável do Mozilla Firefox nos caminhos padrão do Windows."""
    # 1. Procura no PATH do sistema
    which_firefox = shutil.which("firefox.exe") or shutil.which("firefox")
    if which_firefox and os.path.isfile(which_firefox):
        return which_firefox

    # 2. Caminhos padrão das variáveis de ambiente do Windows
    env_vars = ["ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA", "ProgramW6432"]
    for var in env_vars:
        base = os.environ.get(var)
        if base:
            candidate = os.path.join(base, "Mozilla Firefox", "firefox.exe")
            if os.path.isfile(candidate):
                return candidate

    # 3. Fallbacks comuns em drives padrão
    fallbacks = [
        r"C:\Program Files\Mozilla Firefox\firefox.exe",
        r"C:\Program Files (x86)\Mozilla Firefox\firefox.exe",
    ]
    for f in fallbacks:
        if os.path.isfile(f):
            return f

    return None


def show_browser_missing_alert(url: str):
    """Exibe alerta caso nem Chrome nem Firefox sejam encontrados, com opção de prosseguir no navegador padrão."""
    try:
        import tkinter as tk
        from tkinter import messagebox

        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        root.lift()
        root.focus_force()

        titulo = "MailVault Viewer - Navegador Recomendado"
        mensagem = (
            "O MailVault Viewer foi desenvolvido e otimizado exclusivamente para o Google Chrome ou Mozilla Firefox.\n\n"
            "Não foi possível localizar o Google Chrome ou o Mozilla Firefox instalados nos diretórios padrão deste computador.\n\n"
            "Recomendamos fortemente a utilização do Chrome ou Firefox para garantir a melhor visualização dos e-mails e anexos.\n\n"
            "Deseja tentar abrir mesmo assim no navegador padrão do sistema?"
        )
        abrir_padrao = messagebox.askyesno(
            titulo,
            mensagem,
            parent=root,
            icon="warning"
        )
        root.destroy()

        if abrir_padrao:
            webbrowser.open(url)
        else:
            log_debug("Usuário optou por não abrir no navegador padrão após aviso de Chrome/Firefox ausentes.")
    except Exception as e:
        log_debug(f"Erro ao exibir aviso de navegadores: {e}")
        try:
            webbrowser.open(url)
        except Exception:
            pass


def abrir_navegador(port: int):
    """
    Aguarda o servidor responder e aceitar conexões na porta designada
    antes de abrir a interface priorizando Google Chrome ou Mozilla Firefox.
    """
    url = f"http://127.0.0.1:{port}"

    # Aguarda até 10 segundos (50 tentativas com intervalos de 0.2s)
    # verificando se o Uvicorn subiu e está aceitando conexões no socket
    servidor_pronto = False
    for _ in range(50):
        if is_port_in_use(port):
            servidor_pronto = True
            break
        time.sleep(0.2)

    # Se o servidor não subiu no tempo limite, evita abrir o navegador em uma porta inativa
    if not servidor_pronto:
        log_debug(f"Servidor não respondeu em 127.0.0.1:{port} no tempo limite. Abertura do navegador cancelada.")
        return

    # 1. Procura e tenta abrir no Google Chrome
    chrome_path = find_chrome_executable()
    if chrome_path:
        log_debug(f"Abrindo interface no Google Chrome: {chrome_path} ({url})")
        try:
            subprocess.Popen([chrome_path, url])
            return
        except Exception as e:
            log_debug(f"Falha ao iniciar Google Chrome ({e}). Tentando Firefox...")

    # 2. Se não encontrou o Chrome, procura e tenta o Mozilla Firefox
    firefox_path = find_firefox_executable()
    if firefox_path:
        log_debug(f"Abrindo interface no Mozilla Firefox: {firefox_path} ({url})")
        try:
            subprocess.Popen([firefox_path, url])
            return
        except Exception as e:
            log_debug(f"Falha ao iniciar Mozilla Firefox ({e})...")

    # 3. Se nenhum dos dois estiver instalado, avisa o usuário via diálogo nativo
    log_debug("Nem Google Chrome nem Mozilla Firefox foram localizados. Exibindo alerta...")
    show_browser_missing_alert(url)


if __name__ == "__main__":
    # CRÍTICO PARA PYINSTALLER NO WINDOWS: Evita criação de subprocessos em loop infinito
    multiprocessing.freeze_support()

    log_debug("Iniciando MailVault Viewer...")

    # Alocação dinâmica de porta TCP livre para evitar conflitos (ex: WCF/.NET, IIS ou outros apps na porta 8000)
    PORT = encontrar_porta_livre()
    log_debug(f"Porta livre alocada com sucesso: {PORT}")

    # Dispara indexação em segundo plano da pasta configurada
    threading.Thread(target=run_indexing, args=(get_current_directory(),), daemon=True).start()

    # Inicia a thread que abrirá o navegador automaticamente assim que o servidor aceitar conexões
    threading.Thread(target=abrir_navegador, args=(PORT,), daemon=True).start()

    # Importação do Uvicorn com execução direta do objeto app (evita erro de import string "main:app")
    import uvicorn

    try:
        log_debug(f"Executando Uvicorn em 127.0.0.1:{PORT}...")
        # Executar diretamente o objeto 'app' evita que o PyInstaller tente importar "main" dinamicamente
        uvicorn.run(
            app,
            host="127.0.0.1",
            port=PORT,
            log_config=None,  # Previne erro de isatty com --noconsole
            access_log=False  # Desativa logs no console/stdout nulo
        )
    except Exception as e:
        log_debug(f"Erro fatal ao executar Uvicorn: {e}")
        # Se falhar, registra no arquivo de log
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            import traceback
            f.write(traceback.format_exc())
