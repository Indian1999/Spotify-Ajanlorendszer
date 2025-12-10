import numpy as np
import pandas as pd
from collections import defaultdict
from sklearn.metrics.pairwise import cosine_similarity

class CollaborativeFilter:
    GENRES = [
        "pop", "rock", "hip hop", "rap", "r&b", "jazz", "classical",
        "electronic", "dance", "indie", "alternative", "metal",
        "country", "folk", "blues", "reggae", "latin", "k-pop",
        "punk", "soul", "disco", "house", "techno", "ambient",
        "workout", "chill", "party", "study", "sleep", "magyar"
    ]
    
    def __init__(self, spotify_client):
        self.spotify = spotify_client
        self.playlists = []  
        self.playlist_tracks = {} 
        self.track_info = {}  # track_id -> track details
        self.similarity_matrix = None
        
    def collect_playlists(self, genres=None, playlists_per_genre=5, progress_callback=None):
        """
        Publikus playlistek gyűjtése különböző műfajokból.

        Args:
            genres: Lista a keresendő műfajokkal (None = alapértelmezett)
            playlists_per_genre: Hány playlist műfajonként
            progress_callback: Függvény a progress jelzésére (mennyi, mennyiből, üzenet)

        Returns:
            Összegyűjtött playlistek száma
        """
        if genres is None:
            genres = self.GENRES

        total_expected_playlists = len(genres) * playlists_per_genre
        processed_playlists = 0

        for genre_index, genre in enumerate(genres):
            if progress_callback:
                progress_callback(
                    processed_playlists,
                    total_expected_playlists,
                    f"Keresés: {genre}... ({genre_index + 1}/{len(genres)} műfaj)"
                )

            found_playlists = self.spotify.search_playlists(
                query=genre,
                limit=playlists_per_genre
            )

            for playlist in found_playlists:
                # Csak ha még nem láttuk és van benne elég szám
                if (playlist['id'] not in self.playlist_tracks and playlist['tracks_total'] >= 10):

                    self.playlists.append(playlist)

                    tracks = self.spotify.get_playlist_tracks(
                        playlist['id'],
                        limit=100
                    )

                    track_ids = []
                    for track in tracks:
                        track_ids.append(track['id'])
                        if track['id'] not in self.track_info:
                            self.track_info[track['id']] = track

                    self.playlist_tracks[playlist['id']] = track_ids

                processed_playlists += 1
                if progress_callback and processed_playlists % 5 == 0:  # Minden 5. playlistnél
                    progress_callback(
                        processed_playlists,
                        total_expected_playlists,
                        f"Elemzés: {genre}... ({processed_playlists}/{total_expected_playlists} playlist)"
                    )

        if progress_callback:
            progress_callback(total_expected_playlists, total_expected_playlists, "Playlistek betöltve!")

        return len(self.playlists)
    
    def build_matrix(self):
        """
        Playlist-Track mátrix építése.
        
        Returns:
            pandas DataFrame ahol:
            - Sorok: Playlistek
            - Oszlopok: Track ID-k
            - Értékek: 1 ha a track benne van a playlistben, 0 ha nem
        """
        all_tracks = list(self.track_info.keys())
        
        matrix_data = []
        playlist_ids = []
        
        for playlist in self.playlists:
            pid = playlist['id']
            playlist_ids.append(pid)
            
            row = [1 if tid in self.playlist_tracks.get(pid, []) else 0 
                   for tid in all_tracks]
            matrix_data.append(row)
        
        self.matrix = pd.DataFrame(
            matrix_data,
            index=playlist_ids,
            columns=all_tracks
        )
        
        return self.matrix
    
    def calculate_user_similarity(self, user_track_ids):
        """
        Kiszámítja a felhasználó hasonlóságát minden playlisthez.

        Args:
            user_track_ids: Lista a felhasználó kedvenc track ID-jaival

        Returns:
            DataFrame a playlist hasonlósági értékekkel, csökkenő sorrendben
        """
        if self.matrix is None:
            self.build_matrix()

        if self.matrix.shape[1] == 0:
            return pd.DataFrame({
                'playlist_id': [],
                'similarity': [],
                'playlist_name': []
            })

        user_vector = np.array([
            1 if tid in user_track_ids else 0
            for tid in self.matrix.columns
        ]).reshape(1, -1)

        if user_vector.sum() == 0:
            similarities = np.zeros(len(self.matrix))
        else:
            similarities = cosine_similarity(user_vector, self.matrix.values)[0]

        results = pd.DataFrame({
            'playlist_id': self.matrix.index,
            'similarity': similarities
        })

        playlist_names = {p['id']: p['name'] for p in self.playlists}
        results['playlist_name'] = results['playlist_id'].map(playlist_names)

        results = results.sort_values('similarity', ascending=False)

        return results
    
    def get_recommendations(self, user_track_ids, top_k_playlists=10, num_recommendations=20):
        """
        Zenei ajánlások generálása.
        
        Az algoritmus:
        1. Megkeresi a top K leghasonlóbb playlistet
        2. Összegyűjti a számokat ezekből (súlyozva a hasonlósággal)
        3. Kiszűri amit a user már ismer
        4. Visszaadja a top ajánlásokat
        
        Args:
            user_track_ids: Felhasználó kedvenc track ID-jai
            top_k_playlists: Hány playlistet vegyen figyelembe
            num_recommendations: Hány ajánlást adjon
        
        Returns:
            Lista az ajánlott számokkal és pontszámaikkal
        """
        similarities = self.calculate_user_similarity(user_track_ids)

        if similarities.empty:
            return []

        top_playlists = similarities.head(top_k_playlists)
        
        track_scores = defaultdict(float)
        track_sources = defaultdict(list) 
        
        for _, row in top_playlists.iterrows():
            playlist_id = row['playlist_id']
            similarity = row['similarity']
            playlist_name = row['playlist_name']
            
            if similarity > 0: 
                for track_id in self.playlist_tracks.get(playlist_id, []):
                    if track_id not in user_track_ids:
                        track_scores[track_id] += similarity
                        track_sources[track_id].append(playlist_name)
        
        sorted_tracks = sorted(
            track_scores.items(),
            key=lambda x: x[1],
            reverse=True
        )

        # max 3 szám előadónként
        recommendations = []
        artist_counts = defaultdict(int)

        for track_id, score in sorted_tracks:
            track_data = self.track_info.get(track_id, {})
            artist = track_data.get('artist', 'Ismeretlen')

            if artist_counts[artist] < 3:
                artist_counts[artist] += 1
                recommendations.append({
                    'id': track_id,
                    'name': track_data.get('name', 'Ismeretlen'),
                    'artist': artist,
                    'album': track_data.get('album', ''),
                    'score': round(score, 3),
                    'sources': track_sources[track_id][:3],
                    'uri': track_data.get('uri'),
                    'preview_url': track_data.get('preview_url'),
                    'image_url': track_data.get('image_url')
                })

                if len(recommendations) >= num_recommendations:
                    break

        return recommendations
    
    def get_similar_playlists(self, user_track_ids, top_k=5):
        """
        Visszaadja a felhasználóhoz leghasonlóbb playlisteket.
        
        Args:
            user_track_ids: Felhasználó track ID-jai
            top_k: Hány playlistet adjon vissza
        
        Returns:
            Lista a hasonló playlistekkel
        """
        similarities = self.calculate_user_similarity(user_track_ids)
        top = similarities.head(top_k)
        
        results = []
        for _, row in top.iterrows():
            playlist_data = next(
                (p for p in self.playlists if p['id'] == row['playlist_id']),
                {}
            )
            results.append({
                'id': row['playlist_id'],
                'name': row['playlist_name'],
                'similarity': round(row['similarity'] * 100, 1), 
                'owner': playlist_data.get('owner', 'Ismeretlen'),
                'image_url': playlist_data.get('image_url'),
                'uri': playlist_data.get('uri') 
            })

        return results
    
    def get_statistics(self):
        """Statisztikák a gyűjtött adatokról"""
        return {
            'total_playlists': len(self.playlists),
            'total_tracks': len(self.track_info),
            'avg_tracks_per_playlist': np.mean([
                len(tracks) for tracks in self.playlist_tracks.values()
            ]) if self.playlist_tracks else 0
        }