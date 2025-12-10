SPOTIFY_CLIENT_ID = "ide jön a client ID"
SPOTIFY_CLIENT_SECRET = "ide jön a secret key"
SPOTIFY_REDIRECT_URI = "http://127.0.0.1:8888/callback"

# Mikre használjuk a spotify API-t?
SPOTIFY_SCOPES = [
    "user-top-read",           # Top előadók és számok
    "user-library-read",       # Tetszikélt számok
    "user-read-recently-played",  # Nemrég hallgatott
    "playlist-read-private",   # Privát playlistek
    "playlist-read-collaborative"  
]