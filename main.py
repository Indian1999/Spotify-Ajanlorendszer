import sys
import os
import webbrowser
from PyQt6.QtWidgets import QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QListWidget, QListWidgetItem, QProgressBar, QTabWidget, QFrame, QSplitter, QMessageBox, QComboBox, QGroupBox, QGridLayout, QScrollArea
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QSize
from PyQt6.QtGui import QFont, QPixmap, QIcon

from spotify_client import SpotifyClient
from recommender import CollaborativeFilter


class WorkerThread(QThread):
    progress = pyqtSignal(int, int, str)  # mennyi, mennyiből, üzenet
    finished = pyqtSignal(object)
    error = pyqtSignal(str)
    
    def __init__(self, task, *args, **kwargs):
        super().__init__()
        self.task = task
        self.args = args
        self.kwargs = kwargs
    
    def run(self):
        try:
            result = self.task(*self.args, **self.kwargs)
            self.finished.emit(result)
        except Exception as e:
            self.error.emit(str(e))

class TrackListItem(QFrame):
    """Egyedi widget egy zeneszám megjelenítéséhez"""
    
    def __init__(self, track_data, rank=None, parent=None):
        super().__init__(parent)
        self.track_data = track_data
        self.setup_ui(rank)
    
    def setup_ui(self, rank):
        self.setFrameStyle(QFrame.Shape.Box)
        self.setStyleSheet("""
            QFrame {
                background-color: #282828;
                border-radius: 8px;
                padding: 5px;
                margin: 2px;
            }
            QFrame:hover {
                background-color: #383838;
            }
        """)
        
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        
        if rank is not None:
            rank_label = QLabel(f"#{rank}")
            rank_label.setFont(QFont("Arial", 14, QFont.Weight.Bold))
            rank_label.setMinimumWidth(50)
            rank_label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            rank_label.setStyleSheet("color: #1DB954; background-color: transparent;")
            layout.addWidget(rank_label)

        info_layout = QVBoxLayout()


        artist_name = self.track_data.get('artist', 'Ismeretlen előadó')
        track_name = self.track_data.get('name', 'Ismeretlen')
        track_label = QLabel(f"<b>{artist_name}</b> {track_name}")
        track_label.setFont(QFont("Arial", 12))
        track_label.setWordWrap(True)
        track_label.setStyleSheet("color: white; background-color: transparent;")
        info_layout.addWidget(track_label)
        
        layout.addLayout(info_layout, 1)
   
        if self.track_data.get('uri'):
            spotify_btn = QPushButton("▶ Spotify")
            spotify_btn.setFixedWidth(90)
            spotify_btn.setStyleSheet("""
                QPushButton {
                    background-color: #1DB954;
                    color: white;
                    border: none;
                    border-radius: 15px;
                    padding: 8px;
                    font-weight: bold;
                }
                QPushButton:hover {
                    background-color: #1ed760;
                }
            """)
            spotify_btn.clicked.connect(self.open_in_spotify)
            layout.addWidget(spotify_btn)
    
    def open_in_spotify(self):
        uri = self.track_data.get('uri')
        if uri:
            webbrowser.open(uri)

class MainWindow(QMainWindow):
    
    def __init__(self):
        super().__init__()
        self.spotify = SpotifyClient()
        self.recommender = None
        self.user_top_tracks = []
        
        self.setup_ui()
        
    def setup_ui(self):
        self.setWindowTitle("Spotify Zenei Ajánlórendszer")
        self.setMinimumSize(1000, 700)
        self.setStyleSheet("""
            QMainWindow {
                background-color: #121212;
            }
            QLabel {
                color: white;
            }
            QGroupBox {
                color: white;
                font-weight: bold;
                border: 1px solid #333;
                border-radius: 8px;
                margin-top: 10px;
                padding-top: 10px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px;
            }
            QTabWidget::pane {
                border: 1px solid #333;
                background-color: #181818;
                border-radius: 8px;
            }
            QTabBar::tab {
                background-color: #282828;
                color: white;
                padding: 10px 20px;
                margin-right: 2px;
                border-top-left-radius: 8px;
                border-top-right-radius: 8px;
            }
            QTabBar::tab:selected {
                background-color: #1DB954;
            }
            QScrollArea {
                border: none;
                background-color: transparent;
            }
            QProgressBar {
                border: none;
                border-radius: 5px;
                background-color: #333;
                text-align: center;
                color: white;
            }
            QProgressBar::chunk {
                background-color: #1DB954;
                border-radius: 5px;
            }
        """)
        
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setSpacing(15)
        main_layout.setContentsMargins(20, 20, 20, 20)
        
        header = self.create_header()
        main_layout.addWidget(header)
        
        self.tab_widget = QTabWidget()
        main_layout.addWidget(self.tab_widget, 1)
        
        # Menü 1: Bejelentkezés és Top Tracks
        self.profile_tab = self.create_profile_tab()
        self.tab_widget.addTab(self.profile_tab, "Profil")

        # Menü 2: Ajánlások generálás (beállítások)
        self.recommendations_tab = self.create_recommendations_tab()
        self.tab_widget.addTab(self.recommendations_tab, "Ajánlások")

        # Menü 3: Neked ajánljuk (eredmények)
        self.results_tab = self.create_results_tab()
        self.tab_widget.addTab(self.results_tab, "Neked ajánljuk")

        # Menü 4: Hasonló Playlistek
        self.playlists_tab = self.create_playlists_tab()
        self.tab_widget.addTab(self.playlists_tab, "Hasonló Playlistek")
        
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        self.progress_bar.setFixedHeight(25)
        main_layout.addWidget(self.progress_bar)
        
        self.status_label = QLabel("Kérlek jelentkezz be a Spotify fiókoddal!")
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status_label.setStyleSheet("color: #b3b3b3; font-size: 12px;")
        main_layout.addWidget(self.status_label)
    
    def create_header(self):
        header = QFrame()
        header.setStyleSheet("""
            QFrame {
                background-color: #1DB954;
                border-radius: 10px;
                padding: 10px;
            }
        """)
        layout = QHBoxLayout(header)

        title = QLabel("Spotify Zenei Ajánlórendszer")
        title.setFont(QFont("Arial", 24, QFont.Weight.Bold))
        title.setStyleSheet("color: white;")
        layout.addWidget(title)

        layout.addStretch()

        self.user_label = QLabel("")
        self.user_label.setStyleSheet("color: white; font-size: 14px;")
        layout.addWidget(self.user_label)

        self.login_btn = QPushButton("Bejelentkezés Spotify-al")
        self.login_btn.setStyleSheet("""
            QPushButton {
                background-color: white;
                color: #1DB954;
                border: none;
                border-radius: 20px;
                padding: 10px 20px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #f0f0f0;
            }
            QPushButton:disabled {
                background-color: #888;
                color: #ccc;
            }
        """)
        self.login_btn.clicked.connect(self.login_spotify)
        layout.addWidget(self.login_btn)

        self.logout_btn = QPushButton("Kijelentkezés")
        self.logout_btn.setVisible(False)
        self.logout_btn.setStyleSheet("""
            QPushButton {
                background-color: #333;
                color: white;
                border: none;
                border-radius: 15px;
                padding: 8px 15px;
            }
            QPushButton:hover {
                background-color: #555;
            }
        """)
        self.logout_btn.clicked.connect(self.logout_spotify)
        layout.addWidget(self.logout_btn)

        return header
    
    def create_profile_tab(self):
        """Profil tab létrehozása"""
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setSpacing(15)

        range_group = QGroupBox("Adatforrás beállítása")
        range_layout = QHBoxLayout(range_group)

        range_layout.addWidget(QLabel("Forrás:"))
        self.source_combo = QComboBox()
        self.source_combo.addItems([
            "Top számok",
            "Kedvelt számok",
            "Nemrég hallgatott"
        ])
        self.source_combo.setStyleSheet("""
            QComboBox {
                background-color: #282828;
                color: white;
                padding: 8px;
                border-radius: 5px;
                min-width: 150px;
                border: 1px solid #444;
            }
            QComboBox:hover {
                border: 1px solid #1DB954;
            }
            QComboBox::drop-down {
                border: none;
            }
            QComboBox QAbstractItemView {
                background-color: #282828;
                color: white;
                selection-background-color: #1DB954;
                selection-color: white;
                border: 1px solid #1DB954;
            }
        """)
        range_layout.addWidget(self.source_combo)

        self.load_tracks_btn = QPushButton("Számok betöltése")
        self.load_tracks_btn.setEnabled(False)
        self.load_tracks_btn.setStyleSheet("""
            QPushButton {
                background-color: #333;
                color: white;
                padding: 8px 15px;
                border-radius: 5px;
            }
            QPushButton:hover:enabled {
                background-color: #444;
            }
            QPushButton:disabled {
                color: #666;
            }
        """)
        self.load_tracks_btn.clicked.connect(self.load_user_tracks)
        range_layout.addWidget(self.load_tracks_btn)

        range_layout.addStretch()
        layout.addWidget(range_group)
        
        tracks_group = QGroupBox("A te Top 50 számod")
        tracks_layout = QVBoxLayout(tracks_group)
        
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("background-color: #181818;")
        
        self.tracks_container = QWidget()
        self.tracks_layout = QVBoxLayout(self.tracks_container)
        self.tracks_layout.setSpacing(5)
        self.tracks_layout.addStretch()
        
        scroll.setWidget(self.tracks_container)
        tracks_layout.addWidget(scroll)
        
        layout.addWidget(tracks_group, 1)
        
        return tab
    
    def create_recommendations_tab(self):
        """Ajánlások beállítások tab létrehozása"""
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setSpacing(15)

        genres_group = QGroupBox("Válassz műfajokat")
        genres_layout = QVBoxLayout(genres_group)
        genres_layout.setSpacing(10)

        quick_select_layout = QHBoxLayout()

        select_all_btn = QPushButton("Mind")
        select_all_btn.setFixedWidth(80)
        select_all_btn.setStyleSheet("""
            QPushButton {
                background-color: #333;
                color: white;
                padding: 6px;
                border-radius: 5px;
                font-size: 12px;
            }
            QPushButton:hover {
                background-color: #444;
            }
        """)
        select_all_btn.clicked.connect(self.select_all_genres)
        quick_select_layout.addWidget(select_all_btn)

        deselect_all_btn = QPushButton("Törlés")
        deselect_all_btn.setFixedWidth(80)
        deselect_all_btn.setStyleSheet("""
            QPushButton {
                background-color: #333;
                color: white;
                padding: 6px;
                border-radius: 5px;
                font-size: 12px;
            }
            QPushButton:hover {
                background-color: #444;
            }
        """)
        deselect_all_btn.clicked.connect(self.deselect_all_genres)
        quick_select_layout.addWidget(deselect_all_btn)

        quick_select_layout.addStretch()

        self.selected_count_label = QLabel("Kiválasztva: 0")
        self.selected_count_label.setStyleSheet("color: #1DB954; font-weight: bold; font-size: 13px;")
        quick_select_layout.addWidget(self.selected_count_label)

        genres_layout.addLayout(quick_select_layout)

        genres_scroll = QScrollArea()
        genres_scroll.setWidgetResizable(True)
        genres_scroll.setStyleSheet("""
            QScrollArea {
                border: none;
                background-color: transparent;
            }
            QScrollArea > QWidget > QWidget {
                background-color: transparent;
            }
        """)

        genres_container = QWidget()
        genres_container.setStyleSheet("background-color: transparent;")
        genres_grid = QGridLayout(genres_container)
        genres_grid.setSpacing(8)
        genres_grid.setContentsMargins(5, 5, 5, 5)

        self.genre_checkboxes = {}
        for i, genre in enumerate(CollaborativeFilter.GENRES):
            checkbox = QLabel()
            checkbox.setText(f"{genre.title()}")
            checkbox.setAlignment(Qt.AlignmentFlag.AlignCenter)
            checkbox.setStyleSheet("""
                QLabel {
                    color: white;
                    padding: 8px 12px;
                    border-radius: 5px;
                    background-color: #282828;
                    font-size: 17px;
                }
                QLabel:hover {
                    background-color: #383838;
                    cursor: pointer;
                }
            """)
            checkbox.setProperty("checked", False)
            checkbox.setProperty("genre", genre)
            checkbox.mousePressEvent = lambda event, cb=checkbox: self.toggle_genre(cb)

            row = i // 5
            col = i % 5
            genres_grid.addWidget(checkbox, row, col)
            self.genre_checkboxes[genre] = checkbox

        genres_scroll.setWidget(genres_container)
        genres_layout.addWidget(genres_scroll, 1)

        layout.addWidget(genres_group, 1)

        self.generate_btn = QPushButton("Ajánlások generálása")
        self.generate_btn.setEnabled(False)
        self.generate_btn.setFont(QFont("Arial", 13, QFont.Weight.Bold))
        self.generate_btn.setFixedHeight(50)
        self.generate_btn.setStyleSheet("""
            QPushButton {
                background-color: #1DB954;
                color: white;
                border: none;
                border-radius: 25px;
            }
            QPushButton:hover:enabled {
                background-color: #1ed760;
            }
            QPushButton:disabled {
                background-color: #535353;
            }
        """)
        self.generate_btn.clicked.connect(self.generate_recommendations)
        layout.addWidget(self.generate_btn)

        self.stats_label = QLabel("")
        self.stats_label.setStyleSheet("color: #1DB954; font-size: 13px;")
        self.stats_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.stats_label)

        return tab

    def create_results_tab(self):
        """Neked ajánljuk tab létrehozása (ajánlott számok listája)"""
        tab = QWidget()
        layout = QVBoxLayout(tab)

        recs_group = QGroupBox("Neked ajánljuk ezeket a számokat")
        recs_layout = QVBoxLayout(recs_group)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("background-color: #181818;")

        self.recs_container = QWidget()
        self.recs_layout = QVBoxLayout(self.recs_container)
        self.recs_layout.setSpacing(2) 
        self.recs_layout.addStretch()

        scroll.setWidget(self.recs_container)
        recs_layout.addWidget(scroll)

        layout.addWidget(recs_group, 1)

        return tab
    
    def create_playlists_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)

        info_label = QLabel(
            "Ezek a playlistek  hasonlítanak leginkább a te zenei ízlésedhez.\n"
            "A hasonlósági % azt mutatja, mennyi közös szám van a te top számaid és a playlist között."
        )
        info_label.setStyleSheet("color: #888; font-size: 11px; padding: 10px;")
        info_label.setWordWrap(True)
        layout.addWidget(info_label)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("background-color: #181818;")

        self.playlists_container = QWidget()
        self.playlists_layout = QVBoxLayout(self.playlists_container)
        self.playlists_layout.setSpacing(2) 
        self.playlists_layout.addStretch()

        scroll.setWidget(self.playlists_container)
        layout.addWidget(scroll, 1)

        return tab
    
    def login_spotify(self):
        self.status_label.setText("Bejelentkezés folyamatban... (nézd a böngészőt!)")
        self.login_btn.setEnabled(False)

        QApplication.processEvents()

        if self.spotify.authenticate():
            user_name = self.spotify.get_user_display_name()
            self.user_label.setText(f"{user_name}")
            self.status_label.setText(f"Bejelentkezve: {user_name}")
            self.login_btn.setVisible(False)
            self.load_tracks_btn.setEnabled(True)
            self.logout_btn.setVisible(True)

            self.load_user_tracks()
        else:
            self.status_label.setText("Bejelentkezés sikertelen! Próbáld újra.")
            self.login_btn.setEnabled(True)

    def toggle_genre(self, checkbox):
        current = checkbox.property("checked")
        checkbox.setProperty("checked", not current)

        genre = checkbox.property("genre")
        if not current:
            checkbox.setText(f"{genre.title()}")
            checkbox.setStyleSheet("""
                QLabel {
                    color: white;
                    padding: 8px 12px;
                    border-radius: 5px;
                    background-color: #1DB954;
                    font-size: 17px;
                }
                QLabel:hover {
                    background-color: #1ed760;
                    cursor: pointer;
                }
            """)
        else:
            checkbox.setText(f"{genre.title()}")
            checkbox.setStyleSheet("""
                QLabel {
                    color: white;
                    padding: 8px 12px;
                    border-radius: 5px;
                    background-color: #282828;
                    font-size: 17px;
                }
                QLabel:hover {
                    background-color: #383838;
                    cursor: pointer;
                }
            """)

        self.update_genre_count()

    def select_all_genres(self):
        for genre, checkbox in self.genre_checkboxes.items():
            if not checkbox.property("checked"):
                checkbox.setProperty("checked", True)
                checkbox.setText(f"{genre.title()}")
                checkbox.setStyleSheet("""
                    QLabel {
                        color: white;
                        padding: 8px 12px;
                        border-radius: 5px;
                        background-color: #1DB954;
                        font-size: 17px;
                    }
                    QLabel:hover {
                        background-color: #1ed760;
                        cursor: pointer;
                    }
                """)
        self.update_genre_count()

    def deselect_all_genres(self):
        for genre, checkbox in self.genre_checkboxes.items():
            if checkbox.property("checked"):
                checkbox.setProperty("checked", False)
                checkbox.setText(f"{genre.title()}")
                checkbox.setStyleSheet("""
                    QLabel {
                        color: white;
                        padding: 8px 12px;
                        border-radius: 5px;
                        background-color: #282828;
                        font-size: 17px;
                    }
                    QLabel:hover {
                        background-color: #383838;
                        cursor: pointer;
                    }
                """)
        self.update_genre_count()

    def update_genre_count(self):
        selected = sum(1 for cb in self.genre_checkboxes.values() if cb.property("checked"))
        self.selected_count_label.setText(f"Kiválasztva: {selected}")

    def get_selected_genres(self):
        return [genre for genre, cb in self.genre_checkboxes.items() if cb.property("checked")]

    def load_user_tracks(self):
        source_index = self.source_combo.currentIndex()

        self.status_label.setText("Számok betöltése...")
        QApplication.processEvents()

        if source_index == 0: # Top
            self.user_top_tracks = self.spotify.get_user_top_tracks(
                limit=50,
                time_range='medium_term'  # 6 hónap
            )

            # Régen használt és új fiókoknál probléma
            # Ha nincs top tracks, próbáljuk a liked songs-ot
            if not self.user_top_tracks:
                self.status_label.setText("Nincs top szám, kedvelt számok betöltése...")
                QApplication.processEvents()
                self.user_top_tracks = self.spotify.get_saved_tracks(limit=50)
                self.source_combo.setCurrentIndex(1)

        elif source_index == 1:  # Kedvelt számok
            self.user_top_tracks = self.spotify.get_saved_tracks(limit=50)

        else:  # Nemrég hallgatott
            self.user_top_tracks = self.spotify.get_recently_played(limit=50)

        self.clear_layout(self.tracks_layout)

        if self.user_top_tracks:
            for i, track in enumerate(self.user_top_tracks, 1):
                item = TrackListItem(track, rank=i)
                self.tracks_layout.insertWidget(self.tracks_layout.count() - 1, item)

            self.status_label.setText(f"{len(self.user_top_tracks)} szám betöltve!")
            self.generate_btn.setEnabled(True)
        else:
            self.status_label.setText("Nem találtunk számokat. Próbálj másik adatforrást!")
            self.generate_btn.setEnabled(False)
    
    def logout_spotify(self):
        cache_file = ".cache"
        if os.path.exists(cache_file):
            os.remove(cache_file)

        self.spotify = SpotifyClient()
        self.recommender = None
        self.user_top_tracks = []

        self.user_label.setText("")
        self.logout_btn.setVisible(False)
        self.login_btn.setVisible(True)
        self.login_btn.setEnabled(True)
        self.load_tracks_btn.setEnabled(False)
        self.generate_btn.setEnabled(False)

        self.clear_layout(self.tracks_layout)
        self.clear_layout(self.recs_layout)
        self.clear_layout(self.playlists_layout)
        self.stats_label.setText("")

        self.status_label.setText("Kijelentkeztél. Kérlek jelentkezz be újra!")

        self.tab_widget.setCurrentIndex(0)
    
    def generate_recommendations(self):
        selected_genres = self.get_selected_genres()
        if not selected_genres:
            QMessageBox.warning(self, "Nincs műfaj kiválasztva",
                              text="Kérlek válassz ki legalább egy műfajt az ajánlások generálásához!")
            return

        self.generate_btn.setEnabled(False)
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)
        self.status_label.setText("Playlistek keresése és elemzése...")

        self.recommender = CollaborativeFilter(self.spotify)

        target_playlists = 200

        if len(selected_genres) <= 6:
            playlists_per_genre = max(30, target_playlists // len(selected_genres))
        else:
            playlists_per_genre = target_playlists // len(selected_genres)

        def collect_task():
            return self.recommender.collect_playlists(
                genres=selected_genres,
                playlists_per_genre=playlists_per_genre,
                progress_callback=self.update_progress_from_thread
            )

        self.worker = WorkerThread(collect_task)
        self.worker.finished.connect(self.on_collection_finished)
        self.worker.error.connect(self.on_error)
        self.worker.start()
    
    def update_progress_from_thread(self, current, total, message):
        # Ezt a fő szálon kell futtatni
        progress = int((current / total) * 100) if total > 0 else 0
        self.progress_bar.setValue(progress)
        self.status_label.setText(message)
        QApplication.processEvents()
    
    def on_collection_finished(self, result):
        self.status_label.setText("Ajánlások számítása...")
        QApplication.processEvents()
        
        self.recommender.build_matrix()
        
        user_track_ids = [t['id'] for t in self.user_top_tracks]
        
        recommendations = self.recommender.get_recommendations(
            user_track_ids,
            top_k_playlists=15,
            num_recommendations=50
        )
        
        similar_playlists = self.recommender.get_similar_playlists(user_track_ids, top_k=10)
        
        stats = self.recommender.get_statistics()
        self.stats_label.setText(
            f"{stats['total_playlists']} playlist elemezve, "
            f"{stats['total_tracks']} egyedi szám, "
            f"Átlag {stats['avg_tracks_per_playlist']:.0f} szám/playlist"
        )
        
        self.display_recommendations(recommendations)
        self.display_similar_playlists(similar_playlists)

        self.progress_bar.setVisible(False)
        self.generate_btn.setEnabled(True)

        if len(recommendations) == 0:
            self.status_label.setText(
                "Kevés közös szám a kiválasztott playlistekkel. Próbálj más műfajokat!"
            )
        else:
            self.status_label.setText(f"Kész! {len(recommendations)} ajánlás generálva.")

        self.tab_widget.setCurrentIndex(2)
    
    def on_error(self, error_msg):
        """Hiba kezelése"""
        self.progress_bar.setVisible(False)
        self.generate_btn.setEnabled(True)
        self.status_label.setText(f"Hiba: {error_msg}")
        QMessageBox.critical(self, "Hiba", f"Hiba történt: {error_msg}")
    
    def display_recommendations(self, recommendations):
        """Ajánlások megjelenítése"""
        self.clear_layout(self.recs_layout)

        for i, track in enumerate(recommendations, 1):
            item = TrackListItem(track, rank=i)
            self.recs_layout.insertWidget(self.recs_layout.count() - 1, item)
    
    def display_similar_playlists(self, playlists):
        """Hasonló playlistek megjelenítése"""
        self.clear_layout(self.playlists_layout)

        for playlist in playlists:
            frame = QFrame()
            frame.setStyleSheet("""
                QFrame {
                    background-color: #282828;
                    border-radius: 10px;
                    padding: 10px;
                }
                QFrame:hover {
                    background-color: #383838;
                }
            """)

            main_layout = QHBoxLayout(frame)
            main_layout.setSpacing(10)
            main_layout.setContentsMargins(10, 10, 10, 10)

            info_layout = QVBoxLayout()
            info_layout.setSpacing(5)

            name_label = QLabel(playlist['name'])
            name_label.setFont(QFont("Arial", 14, QFont.Weight.Bold))
            name_label.setWordWrap(True)
            name_label.setStyleSheet("color: white; background-color: transparent;")
            info_layout.addWidget(name_label)

            detail_layout = QHBoxLayout()
            detail_layout.setSpacing(15)

            owner_label = QLabel(f"Készítette: {playlist['owner']}")
            owner_label.setStyleSheet("color: #888; background-color: transparent;")
            detail_layout.addWidget(owner_label)

            similarity_label = QLabel(f"{playlist['similarity']}% egyezés")
            similarity_label.setStyleSheet("color: #1DB954; font-weight: bold; background-color: transparent;")
            detail_layout.addWidget(similarity_label)

            detail_layout.addStretch()

            info_layout.addLayout(detail_layout)

            main_layout.addLayout(info_layout, 1)

            if playlist.get('uri'):
                spotify_btn = QPushButton("▶ Spotify")
                spotify_btn.setFixedWidth(90)
                spotify_btn.setStyleSheet("""
                    QPushButton {
                        background-color: #1DB954;
                        color: white;
                        border: none;
                        border-radius: 15px;
                        padding: 8px;
                        font-weight: bold;
                    }
                    QPushButton:hover {
                        background-color: #1ed760;
                    }
                """)
                spotify_btn.clicked.connect(lambda _, uri=playlist['uri']: webbrowser.open(uri))
                main_layout.addWidget(spotify_btn)

            self.playlists_layout.insertWidget(
                self.playlists_layout.count() - 1,
                frame
            )
    
    def clear_layout(self, layout):
        """Layout tartalmának törlése"""
        while layout.count() > 1: 
            item = layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()


def main():
    app = QApplication(sys.argv)

    app.setWindowIcon(QIcon("source/icon.ico"))
    app.setStyle("Fusion")

    window = MainWindow()
    window.setWindowIcon(QIcon("source/icon.ico")) 
    window.showMaximized()  

    sys.exit(app.exec())

if __name__ == "__main__":
    main()