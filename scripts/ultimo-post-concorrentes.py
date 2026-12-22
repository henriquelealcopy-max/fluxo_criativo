#!/usr/bin/env python3
"""Coleta UM post mais recente de cada perfil da lista de concorrentes."""
import json, sys, time, logging, requests
from pathlib import Path
from datetime import datetime, timezone

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ENV_FILE = PROJECT_ROOT / '.env'

logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s', handlers=[logging.StreamHandler(sys.stdout)])
log = logging.getLogger(__name__)

WEB_PROFILE_URL = 'https://i.instagram.com/api/v1/users/web_profile_info/'
FEED_USER_URL   = 'https://www.instagram.com/api/v1/feed/user/{user_id}/'
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
IG_APP_ID = '936619743392459'

PERFIS = [
    'eusoumichellegil', 'thaisgalassioficial', 'marciasensitiva', 'dra.proton',
    'elaineourivesprime', 'mauradealbanesi', 'bethrusso', 'monicatavaresoficial',
    'ramsesgobbi', 'astroloucamente', 'cha.grazik', 'daaguaprovinh0',
    'gustavo.espiritismo', 'feb_oficial', 'leidaatracao', 'karinabonadiu',
    'elaine.oshiro', 'adrianasilveiraoficial1',
]

def ler_env():
    env = {}
    for ln in ENV_FILE.read_text(encoding='utf-8').splitlines():
        ln = ln.strip()
        if not ln or ln.startswith('#') or '=' not in ln: continue
        k, _, v = ln.partition('=')
        env[k.strip()] = v.strip()
    return env

def headers(cookies, ref):
    return {
        'User-Agent': UA, 'X-IG-App-ID': IG_APP_ID,
        'Cookie': '; '.join(f'{k}={v}' for k, v in cookies.items()),
        'Referer': ref, 'Accept': 'application/json, text/plain, */*',
    }

def tipo(mt):
    return {2: 'Reel', 8: 'Carrossel'}.get(mt, 'Foto')

def main():
    env = ler_env()
    cookies = {
        'sessionid':  env.get('IG_COOKIE_SESSIONID', ''),
        'ds_user_id': env.get('IG_COOKIE_DS_USER_ID', ''),
        'csrftoken':  env.get('IG_COOKIE_CSRFTOKEN', ''),
    }
    ativo = (PROJECT_ROOT / 'meus-produtos' / '.ativo').read_text(encoding='utf-8').strip()
    out_dir = PROJECT_ROOT / 'meus-produtos' / ativo / 'entregas' / 'dados' / 'concorrentes-IG'
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / 'ultimo-post.json'

    resultado = {'gerado_em': datetime.now().isoformat(), 'perfis': []}

    for u in PERFIS:
        try:
            log.info(f'@{u}...')
            r = requests.get(WEB_PROFILE_URL, params={'username': u},
                           headers=headers(cookies, f'https://www.instagram.com/{u}/'), timeout=60)
            r.raise_for_status()
            user = r.json().get('data', {}).get('user') or {}
            uid = user.get('id') or user.get('pk')
            seg = (user.get('edge_followed_by') or {}).get('count', 0)

            time.sleep(1)
            r2 = requests.get(FEED_USER_URL.format(user_id=uid), params={'count': 3},
                            headers=headers(cookies, f'https://www.instagram.com/{u}/'), timeout=60)
            r2.raise_for_status()
            items = r2.json().get('items', []) or []
            items.sort(key=lambda x: x.get('taken_at', 0), reverse=True)

            if items:
                it = items[0]
                cap = (it.get('caption') or {})
                cap_text = cap.get('text', '') if isinstance(cap, dict) else ''
                ts = it.get('taken_at', 0)
                data_str = datetime.fromtimestamp(ts, tz=timezone.utc).strftime('%Y-%m-%d') if ts else ''
                likes = it.get('like_count') or 0
                com = it.get('comment_count') or 0
                eng = round((likes + com) / max(seg, 1) * 100, 3)
                resultado['perfis'].append({
                    'username': u, 'seguidores': seg,
                    'code': it.get('code'),
                    'url': f'https://instagram.com/p/{it.get("code")}/',
                    'tipo': tipo(it.get('media_type')),
                    'data': data_str, 'likes': likes, 'comentarios': com,
                    'views': it.get('play_count') or 0,
                    'engajamento': eng,
                    'caption': cap_text,
                })
                log.info(f'  {data_str} {tipo(it.get("media_type"))} eng={eng}%')
            time.sleep(2)
        except Exception as e:
            log.error(f'@{u} erro: {e}')
            resultado['perfis'].append({'username': u, 'erro': str(e)})

    out_file.write_text(json.dumps(resultado, ensure_ascii=False, indent=2), encoding='utf-8')
    log.info(f'salvo: {out_file}')

if __name__ == '__main__':
    main()
