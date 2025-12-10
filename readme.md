# Spotify Zenei Ajánlórendszer

Kollaboratív szűrés alapú zenei ajánlórendszer PyQt6 grafikus felülettel.

## Leírás

Ez az alkalmazás a Spotify API-t használja, hogy személyre szabott zenei ajánlásokat készítsen a felhasználó ízlése alapján. A rendszer publikus playlistek elemzésével találja meg azokat a számokat, amelyek a legnagyobb valószínűséggel tetszeni fognak.

## Telepítés

### Előkövetelmények

- **Python 3.8+**
- Spotify fiók
- Internet kapcsolat

### 1. Virtuális környezet létrehozása *(Opcionális, de ajánlott)*

A projekt saját virtuális környezetének létrehozása izolált függőségkezelést biztosít:

```bash
# Virtuális környezet létrehozása
python -m venv venv

# Aktiválás Windows-on
venv\Scripts\activate

# Aktiválás Linux-on
source venv/bin/activate
```

### 2. Függőségek telepítése

A projekt könyvtárában futtasd:

```bash
pip install -r requirements.txt
```

Ez telepíti az összes szükséges csomagot:
- PyQt6 (grafikus felület)
- spotipy (Spotify API kliens)
- numpy (numerikus számítások)
- pandas (adatkezelés)
- scikit-learn (gépi tanulás, hasonlóság számítás)

### 3. Spotify Developer beállítás

1. Menj a <a href="https://developer.spotify.com/dashboard" target="_blank">Spotify Developer Dashboard</a>-ra
2. Jelentkezz be és hozz létre egy új alkalmazást
3. A beállításoknál add hozzá a Redirect URI-t: `http://127.0.0.1:8888/callback`
4. Másold ki a **Client ID** és **Client Secret** értékeket

### 4. Konfiguráció

Nyisd meg a `config.py` fájlt és írd be a saját Spotify API hitelesítő adataidat:

```python
SPOTIFY_CLIENT_ID = "ide jön a client id"
SPOTIFY_CLIENT_SECRET = "ide jön a secret key"
```

## Futtatás

```bash
python main.py
```

Az alkalmazás teljes képernyős módban nyílik meg, és a fejlécben található gombbal tudsz bejelentkezni Spotify fiókodba.

## Az ajánlórendszer működése

Az alkalmazás **kollaboratív szűrés** (collaborative filtering) módszerét használja publikus Spotify playlistek alapján.

**Alapelv**: Ha más emberek playlistjeiben hasonló zenék vannak együtt a te kedvenceiddel, akkor azok a playlistek más számai is valószínűleg tetszenek majd neked.

**A folyamat lépései**:

1. **Adatgyűjtés**: Lekérdezi a top 50 számodat és publikus playlisteket a kiválasztott műfajokból
2. **Mátrix építés**: Playlist × Track mátrixot készít (1 = benne van, 0 = nincs benne)
3. **Hasonlóság számítás**: Koszinusz hasonlóság alapján összehasonlítja a profilodat minden playlisttel
4. **Ajánlás generálás**: A leghasonlóbb playlistekből kigyűjti a számokat, súlyozza őket, és kiszűri amit már ismersz, limitálja az egyes előadók előfordulásait

## Az alkalmazás használata

1. **Bejelentkezés**: Kattints a **"Bejelentkezés Spotify-al"** gombra a fejlécben, és engedélyezd a hozzáférést
2. **Top számok**: A **"Top számok"** fülön láthatod és töltheted be a kedvenc számaidat. A **▶️ Spotify** gombbal megnyithatod őket
3. **Ajánlások**: Válassz műfajokat, majd kattints az **"Ajánlások generálása"** gombra
4. **Hasonló playlistek**: Nézd meg a hozzád leginkább illő publikus playlisteket

---

**Készítette**: Hauer Szabolcs