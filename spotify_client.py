import spotipy
from spotipy.oauth2 import SpotifyOAuth
from config import SPOTIFY_CLIENT_ID, SPOTIFY_CLIENT_SECRET, SPOTIFY_REDIRECT_URI, SPOTIFY_SCOPES


class SpotifyClient:
    def __init__(self):
        self.sp = None
        self.user_info = None
        
    def authenticate(self):
        try:
            auth_manager = SpotifyOAuth(
                client_id=SPOTIFY_CLIENT_ID,
                client_secret=SPOTIFY_CLIENT_SECRET,
                redirect_uri=SPOTIFY_REDIRECT_URI,
                scope=" ".join(SPOTIFY_SCOPES),
                open_browser=True
            )
            self.sp = spotipy.Spotify(auth_manager=auth_manager)
            self.user_info = self.sp.current_user()
            return True
        except Exception as e:
            print(f"Autentikációs hiba: {e}")
            return False
    
    def get_user_display_name(self):
        if self.user_info:
            return self.user_info.get('display_name', 'Ismeretlen')
        return None
    
    def get_user_top_tracks(self, limit=50, time_range='medium_term'):
        if not self.sp:
            return []
        
        try:
            results = self.sp.current_user_top_tracks(limit=limit, time_range=time_range)
            tracks = []
            for item in results['items']:
                tracks.append({
                    'id': item['id'],
                    'name': item['name'],
                    'artist': item['artists'][0]['name'],
                    'album': item['album']['name'],
                    'uri': item['uri'],
                    'preview_url': item.get('preview_url'), # Ez úgy néz ki mindenhol null, de benthagyom hátha, nem zavar sok vizet
                    'image_url': item['album']['images'][0]['url'] if item['album']['images'] else None
                })
            
            return tracks
        except Exception as e:
            print(f"Hiba a top tracks lekérésekor: {e}")
            import traceback
            traceback.print_exc()
            return []
    
    def get_saved_tracks(self, limit=50):
        """
        Felhasználó kedvelt számainak lekérdezése.
        
        Args:
            limit: Max számok száma
        
        Returns:
            Lista a számok adataival
        """
        if not self.sp:
            return []
        
        try:
            results = self.sp.current_user_saved_tracks(limit=limit)
            tracks = []
            for item in results['items']:
                track = item['track']
                if track and track.get('id'):
                    tracks.append({
                        'id': track['id'],
                        'name': track['name'],
                        'artist': track['artists'][0]['name'] if track['artists'] else 'Ismeretlen',
                        'album': track['album']['name'] if track.get('album') else '',
                        'uri': track['uri'],
                        'preview_url': track.get('preview_url'),
                        'image_url': track['album']['images'][0]['url'] if track.get('album') and track['album'].get('images') else None
                    })
            
            return tracks
        except Exception as e:
            print(f"Hiba a saved tracks lekérésekor: {e}")
            import traceback
            traceback.print_exc()
            return []
    
    def get_recently_played(self, limit=50):
        """
        Nemrég játszott számok lekérdezése.
        
        Args:
            limit: Max számok száma
        
        Returns:
            Lista a számok adataival
        """
        if not self.sp:
            return []
        
        try:
            results = self.sp.current_user_recently_played(limit=limit)
            tracks = []
            seen_ids = set()  # Előfordulhatnak ismétlődések
            
            for item in results['items']:
                track = item['track']
                if track and track.get('id') and track['id'] not in seen_ids:
                    seen_ids.add(track['id'])
                    tracks.append({
                        'id': track['id'],
                        'name': track['name'],
                        'artist': track['artists'][0]['name'] if track['artists'] else 'Ismeretlen',
                        'album': track['album']['name'] if track.get('album') else '',
                        'uri': track['uri'],
                        'preview_url': track.get('preview_url'),
                        'image_url': track['album']['images'][0]['url'] if track.get('album') and track['album'].get('images') else None
                    })
            
            return tracks
        except Exception as e:
            print(f"Hiba a recently played lekérésekor: {e}")
            import traceback
            traceback.print_exc()
            return []
    
    def search_playlists(self, query, limit=50):
        """
        Publikus playlistek keresése.

        Args:
            query: Keresési kifejezés (pl. műfaj neve)
            limit: Max találatok száma

        Returns:
            Lista a playlist adatokkal
        """
        if not self.sp:
            return []

        try:
            playlists = []
            # Spotify API max 50 eredmény ad vissza
            max_per_request = 50
            offset = 0

            while len(playlists) < limit:
                remaining = limit - len(playlists)
                batch_limit = min(remaining, max_per_request)

                results = self.sp.search(
                    q=query,
                    type='playlist',
                    limit=batch_limit,
                    offset=offset
                )

                batch_items = results['playlists']['items']

                if not batch_items:
                    break

                for item in batch_items:
                    if item:  # Néha None értékek is lehetnek
                        playlists.append({
                            'id': item['id'],
                            'name': item['name'],
                            'owner': item['owner']['display_name'],
                            'tracks_total': item['tracks']['total'],
                            'uri': item['uri'],
                            'image_url': item['images'][0]['url'] if item['images'] else None
                        })

                offset += batch_limit

                if len(batch_items) < batch_limit:
                    break

            return playlists
        except Exception as e:
            print(f"Hiba a playlist keresésekor: {e}")
            return []
    
    def get_playlist_tracks(self, playlist_id, limit=100):
        """
        Egy playlist számainak lekérdezése.

        Args:
            playlist_id: Playlist azonosító
            limit: Max számok száma

        Returns:
            Lista a számok ID-jával és alapadataival
        """
        if not self.sp:
            return []

        try:
            tracks = []
            # Spotify API: max 100 szám per kérés
            max_per_request = 100
            offset = 0

            while len(tracks) < limit:
                remaining = limit - len(tracks)
                batch_limit = min(remaining, max_per_request)

                results = self.sp.playlist_tracks(
                    playlist_id,
                    limit=batch_limit,
                    offset=offset
                )

                batch_items = results['items']

                if not batch_items:
                    break

                for item in batch_items:
                    track = item.get('track')
                    if track and track.get('id'):  # Néha None 
                        tracks.append({
                            'id': track['id'],
                            'name': track['name'],
                            'artist': track['artists'][0]['name'] if track['artists'] else 'Ismeretlen',
                            'album': track['album']['name'] if track.get('album') else '',
                            'uri': track['uri'],
                            'preview_url': track.get('preview_url'),
                            'image_url': track['album']['images'][0]['url'] if track.get('album') and track['album'].get('images') else None
                        })

                offset += batch_limit

                if len(batch_items) < batch_limit:
                    break

            return tracks
        except Exception as e:
            print(f"Hiba a playlist tracks lekérésekor: {e}")
            return []
    
    def get_track_details(self, track_id):
        if not self.sp:
            return None
        
        try:
            return self.sp.track(track_id)
        except Exception as e:
            print(f"Hiba a track lekérésekor: {e}")
            return None