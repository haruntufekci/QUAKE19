"""QUAKE19 launcher (UI/UX FINAL POLISH 001, gorev 002).
Uygulama yalnizca kullanici actiginda calisir:
- uvicorn ayni surecte thread olarak calisir,
- kendi penceresi (tkinter) acilir,
- pencere kapatilinca GRACEFUL shutdown: SeedLink/WS/FDSN baglantilari kesilir,
  poller durur, SQLite ve arsiv kontrollu kapanir, thread'ler biter.
Arka planda gizli surec birakmaz. Otomatik baslangic / servis / zamanlanmis gorev yoktur.
"""
import sys, threading, time, socket, webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
PORT = 8719
URL = f'http://127.0.0.1:{PORT}/'


def port_open(port=PORT):
    with socket.socket() as s:
        return s.connect_ex(('127.0.0.1', port)) == 0


def main():
    import os
    # pythonw.exe'de stdout/stderr yoktur; uvicorn log yapilandirmasi bunlari bekler
    if sys.stdout is None:
        sys.stdout = open(os.devnull, 'w')
    if sys.stderr is None:
        sys.stderr = open(os.devnull, 'w')
    if port_open():
        # Zaten calisan bir QUAKE19 var: yalniz tarayiciyi ac, yeni surec baslatma.
        webbrowser.open(URL)
        return 0

    import uvicorn
    from app import app as fastapi_app

    server = uvicorn.Server(uvicorn.Config(fastapi_app, host='127.0.0.1', port=PORT, log_level='warning'))
    fastapi_app.state.server = server
    t = threading.Thread(target=server.run, daemon=True, name='uvicorn')
    t.start()

    for _ in range(240):
        time.sleep(0.5)
        if port_open():
            break
    # Yerel uygulama penceresi (WebView2): kendi ikonu, simge durumuna kucult / tam ekran / kapat
    if '--native' in sys.argv:
        import webview
        ico = ROOT / 'assets' / 'quake19.ico'
        window = webview.create_window('QUAKE19 · Sismik Radar 360°', URL, width=1600, height=1000,
                                       maximized=True, background_color='#0a141f', confirm_close=False)
        # Sunucu baska yoldan (tarayici/API Kapat dugmesi) kapanirsa pencereyi de kapat
        def _monitor():
            while t.is_alive():
                time.sleep(0.5)
            try:
                window.destroy()
            except Exception:
                pass
        threading.Thread(target=_monitor, daemon=True).start()
        webview.start(icon=str(ico) if ico.exists() else None)
        server.should_exit = True
        t.join(timeout=30)
        return 0
    webbrowser.open(URL)

    # Pencere varsayilan olarak GOSTERILMEZ; istenirse --window veya Q19_WINDOW=1
    import os
    if '--window' not in sys.argv and os.environ.get('Q19_WINDOW') != '1':
        # pencere yok: sunucu kapanana kadar (tarayicidaki Kapat dugmesi -> /api/shutdown) bekle
        t.join()
        return 0

    import tkinter as tk
    root = tk.Tk()
    root.title('QUAKE19 · Sismik Radar 360°')
    root.geometry('430x232')
    root.resizable(False, False)
    try:
        ico = ROOT / 'assets' / 'quake19.ico'
        if ico.exists():
            root.iconbitmap(str(ico))
    except Exception:
        pass
    lbl = tk.Label(root, text='QUAKE19 çalışıyor', font=('Segoe UI', 14, 'bold'),
                   fg='#0b5f58')
    lbl.pack(pady=(16, 2))
    sub = tk.Label(root, text=URL + '\nBu pencereyi kapatmak uygulamayı ve tüm bağlantılarını durdurur.',
                   font=('Segoe UI', 9), fg='#444')
    sub.pack()
    tk.Label(root, text='Designed & Engineered by · HT Technology',
             font=('Segoe UI', 10, 'bold'), fg='#0b5f58').pack(pady=(8, 0))
    tk.Label(root, text='Harun Tüfekci · Kurucu ve bağımsız araştırmacı · © 2026',
             font=('Segoe UI', 9), fg='#444').pack()
    orcid = tk.Label(root, text='ORCID: 0009-0001-9729-7861', font=('Segoe UI', 9, 'underline'),
                     fg='#0b5f58', cursor='hand2', takefocus=True)
    orcid.pack()
    orcid.bind('<Button-1>', lambda event: webbrowser.open('https://orcid.org/0009-0001-9729-7861'))
    orcid.bind('<Return>', lambda event: webbrowser.open('https://orcid.org/0009-0001-9729-7861'))
    state = tk.Label(root, text='', font=('Segoe UI', 9), fg='#666')
    state.pack(pady=6)

    closing = {'done': False}

    def on_close():
        if closing['done']:
            return
        closing['done'] = True
        state.config(text='Bağlantılar kapatılıyor, arşiv ve veritabanı güvenle kapatılıyor…')
        server.should_exit = True
        # Arayuzu dondurmadan kapanisi izle: sunucu thread'i bitince pencere kapanir
        def wait_closed():
            if t.is_alive():
                root.after(250, wait_closed)
            else:
                root.destroy()
        root.after(250, wait_closed)

    def poll_state():
        if closing['done']:
            return
        if not t.is_alive():
            # sunucu baska yoldan (or. /api/shutdown) kapandi: pencereyi de kapat
            root.destroy()
            return
        state.config(text='Sunucu: çalışıyor · bağlantılar aktif' if port_open() else 'Sunucu: durdu')
        root.after(2000, poll_state)

    root.protocol('WM_DELETE_WINDOW', on_close)
    root.after(500, poll_state)
    # test kancasi: Q19_AUTOCLOSE=<sn> ile pencere kapanis davranisi dogrulanabilir
    import os
    auto = os.environ.get('Q19_AUTOCLOSE')
    if auto:
        root.after(int(float(auto) * 1000), on_close)
    root.mainloop()
    # Pencere kapandi: sunucu thread'i bitti mi?
    t.join(timeout=10)
    return 0 if not t.is_alive() else 1


if __name__ == '__main__':
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception:
        import traceback
        try:
            log_dir = ROOT / 'logs'
            log_dir.mkdir(parents=True, exist_ok=True)
            (log_dir / 'launcher_crash.log').write_text(traceback.format_exc(), encoding='utf-8')
        except Exception:
            pass
        raise
