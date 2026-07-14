import sys
import os
import re
import subprocess
import time
import socket
import urllib.request
import urllib.parse
import json

try:
    from PyQt6.QtCore import Qt, QThread, pyqtSignal
    from PyQt6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout, 
                                 QLabel, QPushButton, QSystemTrayIcon, QMenu, QFrame, 
                                 QMessageBox, QScrollArea, QInputDialog, QProgressDialog,
                                 QTabWidget, QSlider, QLineEdit, QComboBox, QDialog, QListWidget)
    from PyQt6.QtGui import QIcon, QAction
    
    LEFT_BUTTON = Qt.MouseButton.LeftButton
    HAND_CURSOR = Qt.CursorShape.PointingHandCursor
    SCROLL_OFF = Qt.ScrollBarPolicy.ScrollBarAlwaysOff
    SCROLL_NEEDED = Qt.ScrollBarPolicy.ScrollBarAsNeeded
    ALIGN_CENTER = Qt.AlignmentFlag.AlignCenter
    SLIDER_ORIENT = Qt.Orientation.Horizontal
    ACCEPTED = QDialog.DialogCode.Accepted
except ImportError:
    from PyQt5.QtCore import Qt, QThread, pyqtSignal
    from PyQt5.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout, 
                                 QLabel, QPushButton, QSystemTrayIcon, QMenu, QAction, 
                                 QFrame, QMessageBox, QScrollArea, QInputDialog, QProgressDialog,
                                 QTabWidget, QSlider, QLineEdit, QComboBox, QDialog, QListWidget)
    from PyQt5.QtGui import QIcon
    
    LEFT_BUTTON = Qt.LeftButton
    HAND_CURSOR = Qt.PointingHandCursor
    SCROLL_OFF = Qt.ScrollBarAlwaysOff
    SCROLL_NEEDED = Qt.ScrollBarAsNeeded
    ALIGN_CENTER = Qt.AlignCenter
    SLIDER_ORIENT = Qt.Horizontal
    ACCEPTED = QDialog.Accepted

CONFIG_PATH = os.path.expanduser("~/.config/speech-dispatcher/modules/kokoro-generic.conf")
REPO_CONFIG_PATH = os.path.expanduser("~/kokoro/model_repo.txt")

def get_current_repo():
    if os.path.exists(REPO_CONFIG_PATH):
        try:
            with open(REPO_CONFIG_PATH, "r") as f:
                val = f.read().strip()
                if val:
                    return val
        except Exception:
            pass
    return "hexgrad/Kokoro-82M"

def save_current_repo(repo_id):
    try:
        os.makedirs(os.path.dirname(REPO_CONFIG_PATH), exist_ok=True)
        with open(REPO_CONFIG_PATH, "w") as f:
            f.write(repo_id.strip())
    except Exception as e:
        print(f"Error saving repo config: {e}", file=sys.stderr)

def get_downloaded_models():
    models = ["hexgrad/Kokoro-82M"]  # Always include standard
    cache_dir = os.path.expanduser("~/.cache/huggingface/hub/")
    if os.path.exists(cache_dir):
        try:
            for item in os.listdir(cache_dir):
                if item.startswith("models--"):
                    parts = item.split("--")
                    if len(parts) >= 3:
                        author = parts[1]
                        repo = "--".join(parts[2:])
                        repo_id = f"{author}/{repo}"
                        if repo_id not in models:
                            models.append(repo_id)
        except Exception:
            pass
    return models

def get_custom_voices():
    custom_dir = os.path.expanduser("~/kokoro/custom_voices/")
    voices = []
    if os.path.exists(custom_dir):
        try:
            for file in os.listdir(custom_dir):
                if file.endswith(".pt"):
                    voice_id = file[:-3]
                    voices.append({
                        "id": voice_id,
                        "name": voice_id.replace("_", " ").title() + " (Blend)",
                        "desc": "Custom blended voice"
                    })
        except Exception:
            pass
    return voices

def get_voices_for_model(repo_id):
    # For default standard model, return descriptive preset names for all EN voices
    if repo_id == "hexgrad/Kokoro-82M":
        standard = [
            # British Male
            {"id": "bm_george", "name": "George (British Male)", "desc": "Classic, theatrical & formal - #1 for High Fantasy narration"},
            {"id": "bm_lewis", "name": "Lewis (British Male)", "desc": "Deep, calm, and slow-paced - Great for gritty or dark fantasy narration"},
            {"id": "bm_fable", "name": "Fable (British Male)", "desc": "Fairytale, expressive, and mystical - Great for whimsical fantasy narration"},
            {"id": "bm_daniel", "name": "Daniel (British Male)", "desc": "Clear, steady, and modern narration tone"},
            # British Female
            {"id": "bf_emma", "name": "Emma (British Female)", "desc": "Expressive, animated, and engaging storyteller"},
            {"id": "bf_isabella", "name": "Isabella (British Female)", "desc": "Sophisticated, elegant, and majestic storytelling tone"},
            {"id": "bf_lily", "name": "Lily (British Female)", "desc": "Warm, gentle, and friendly storytelling tone"},
            # American Male
            {"id": "am_michael", "name": "Michael (American Male)", "desc": "Deep, dramatic, and resonant narrator voice - Great for Epic Fantasy"},
            {"id": "am_adam", "name": "Adam (American Male)", "desc": "Clean, steady, and professional storytelling tone"},
            # American Female
            {"id": "af_heart", "name": "Heart (American Female)", "desc": "Warm, natural, and highly relatable narrator"},
            {"id": "af_bella", "name": "Bella (American Female)", "desc": "Crisp, articulate, and clear storyteller"},
            {"id": "af_sarah", "name": "Sarah (American Female)", "desc": "Dynamic, bright, and energetic narrator"},
            {"id": "af_nicole", "name": "Nicole (American Female)", "desc": "Soft, whispering, and gentle storytelling tone"},
            {"id": "af_sky", "name": "Sky (American Female)", "desc": "Energetic, youthful, and modern storytelling tone"}
        ]
        standard.extend(get_custom_voices())
        return standard
    
    # Otherwise, scan model directory for .pt files
    voices = []
    cache_dir = os.path.expanduser("~/.cache/huggingface/hub/")
    repo_folder = "models--" + repo_id.replace("/", "--")
    repo_path = os.path.join(cache_dir, repo_folder, "snapshots")
    
    if os.path.exists(repo_path):
        try:
            snapshots = os.listdir(repo_path)
            if snapshots:
                snapshot_dir = os.path.join(repo_path, snapshots[0])
                voices_dir = os.path.join(snapshot_dir, "voices")
                if os.path.exists(voices_dir):
                    for file in os.listdir(voices_dir):
                        if file.endswith(".pt"):
                            voice_id = file[:-3]
                            voices.append({
                                "id": voice_id,
                                "name": voice_id.replace("_", " ").title(),
                                "desc": f"Custom voice from {repo_id}"
                            })
                else:
                    # Recursive fallback
                    for root, dirs, files in os.walk(snapshot_dir):
                        for file in files:
                            if file.endswith(".pt") and "voice" in root:
                                voice_id = file[:-3]
                                voices.append({
                                    "id": voice_id,
                                    "name": voice_id.replace("_", " ").title(),
                                    "desc": f"Custom voice from {repo_id}"
                                })
        except Exception:
            pass
            
    if not voices:
        voices = [
            {"id": "bm_george", "name": "George (Fallback)", "desc": "Standard narrator voice"},
            {"id": "af_heart", "name": "Heart (Fallback)", "desc": "Standard warm voice"}
        ]
    return voices

class ModelUpdaterThread(QThread):
    finished_signal = pyqtSignal(bool, str)
    
    def __init__(self, repo_id):
        super().__init__()
        self.repo_id = repo_id
        
    def run(self):
        try:
            # Upgrade kokoro library in the venv
            pip_cmd = ["/home/holako/kokoro/venv/bin/pip", "install", "--upgrade", "kokoro"]
            res1 = subprocess.run(pip_cmd, capture_output=True, text=True)
            if res1.returncode != 0:
                self.finished_signal.emit(False, f"Pip upgrade failed:\n{res1.stderr}")
                return
                
            # Download repository weights from Hugging Face
            python_code = f"""
from huggingface_hub import snapshot_download
import sys
try:
    print('Downloading repository "{self.repo_id}"...')
    snapshot_download(repo_id="{self.repo_id}")
    print('Download complete.')
except Exception as e:
    print(f'Error downloading model: {{e}}', file=sys.stderr)
    sys.exit(1)
"""
            python_cmd = ["/home/holako/kokoro/venv/bin/python", "-c", python_code]
            res2 = subprocess.run(python_cmd, capture_output=True, text=True)
            if res2.returncode != 0:
                self.finished_signal.emit(False, f"Hugging Face download failed:\n{res2.stderr}")
                return
                
            # Pre-load the new model to test if it's compatible
            test_code = f"""
from kokoro import KPipeline
import sys
try:
    KPipeline(lang_code='a', repo_id="{self.repo_id}")
except Exception as e:
    print(f'Model validation failed: {{e}}', file=sys.stderr)
    sys.exit(1)
"""
            python_cmd2 = ["/home/holako/kokoro/venv/bin/python", "-c", test_code]
            res3 = subprocess.run(python_cmd2, capture_output=True, text=True)
            if res3.returncode != 0:
                self.finished_signal.emit(False, f"Model validation failed (it might not be a valid Kokoro-compatible PyTorch repository):\n{res3.stderr}")
                return
                
            # Save the new repo configuration
            save_current_repo(self.repo_id)
            self.finished_signal.emit(True, f"Model '{self.repo_id}' successfully installed!")
        except Exception as e:
            self.finished_signal.emit(False, str(e))

class ServiceRestarterThread(QThread):
    finished_signal = pyqtSignal(bool, str)
    
    def __init__(self, repo_id, voice_id):
        super().__init__()
        self.repo_id = repo_id
        self.voice_id = voice_id
        
    def run(self):
        try:
            # 1. Update configurations
            save_current_repo(self.repo_id)
            
            if os.path.exists(CONFIG_PATH):
                with open(CONFIG_PATH, "r") as f:
                    lines = f.readlines()
                new_lines = []
                replaced = False
                for line in lines:
                    if re.match(r'^\s*DefaultVoice', line):
                        new_lines.append(f'DefaultVoice "{self.voice_id}"\n')
                        replaced = True
                    else:
                        new_lines.append(line)
                if not replaced:
                    new_lines.append(f'DefaultVoice "{self.voice_id}"\n')
                with open(CONFIG_PATH, "w") as f:
                    f.writelines(new_lines)
            
            # 2. Restart services
            subprocess.run(["systemctl", "--user", "restart", "kokoro.service"])
            subprocess.run(["systemctl", "--user", "restart", "speech-dispatcher.service", "speech-dispatcher.socket"])
            
            # 3. Wait and poll socket to check when it becomes active
            runtime_dir = os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")
            SOCKET_PATH = os.path.join(runtime_dir, "kokoro.socket")
            
            max_attempts = 30  # Wait up to 15 seconds
            connected = False
            
            for _ in range(max_attempts):
                time.sleep(0.5)
                try:
                    test_sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                    test_sock.connect(SOCKET_PATH)
                    test_sock.close()
                    connected = True
                    break
                except Exception:
                    pass
            
            if connected:
                self.finished_signal.emit(True, f"Successfully loaded model '{self.repo_id}' with voice '{self.voice_id}'.")
            else:
                self.finished_signal.emit(False, "Service restarted, but connection timed out. The model might still be loading.")
                
        except Exception as e:
            self.finished_signal.emit(False, f"Error restarting services: {e}")

class VoiceBlenderThread(QThread):
    finished_signal = pyqtSignal(bool, str)
    
    def __init__(self, voice_a, voice_b, ratio, name):
        super().__init__()
        self.voice_a = voice_a
        self.voice_b = voice_b
        self.ratio = ratio
        self.name = name
        
    def run(self):
        try:
            python_code = f"""
import torch
import os
import sys
from kokoro import KPipeline

try:
    pipeline = KPipeline(lang_code='a')
    voice_a_tensor = pipeline.load_voice('{self.voice_a}')
    voice_b_tensor = pipeline.load_voice('{self.voice_b}')

    ratio_b = {self.ratio / 100.0}
    ratio_a = 1.0 - ratio_b

    custom_tensor = (voice_a_tensor * ratio_a) + (voice_b_tensor * ratio_b)

    dest_dir = os.path.expanduser("~/kokoro/custom_voices")
    os.makedirs(dest_dir, exist_ok=True)
    dest_path = os.path.join(dest_dir, "{self.name}.pt")
    torch.save(custom_tensor, dest_path)
    print("Success")
except Exception as e:
    print(f"Error: {{e}}", file=sys.stderr)
    sys.exit(1)
"""
            python_cmd = ["/home/holako/kokoro/venv/bin/python", "-c", python_code]
            res = subprocess.run(python_cmd, capture_output=True, text=True)
            if res.returncode == 0:
                self.finished_signal.emit(True, f"Blended voice '{self.name}' successfully created!")
            else:
                self.finished_signal.emit(False, f"Blending failed:\n{res.stderr}")
        except Exception as e:
            self.finished_signal.emit(False, str(e))

class HFSearchThread(QThread):
    results_signal = pyqtSignal(list, str)
    
    def __init__(self, query):
        super().__init__()
        self.query = query
        
    def run(self):
        try:
            url = f"https://huggingface.co/api/models?search={urllib.parse.quote(self.query)}&sort=downloads&direction=-1&limit=20"
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=5) as response:
                data = json.loads(response.read().decode())
                
            model_ids = [item["modelId"] for item in data if "modelId" in item]
            self.results_signal.emit(model_ids, "")
        except Exception as e:
            self.results_signal.emit([], str(e))

class InstallModelDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Search & Install Model")
        self.setFixedSize(380, 400)
        self.selected_repo = None
        self.init_ui()
        
    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(15, 15, 15, 15)
        layout.setSpacing(10)
        
        # Search controls
        search_layout = QHBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search Hugging Face (e.g. 'kokoro')...")
        self.search_input.returnPressed.connect(self.perform_search)
        search_layout.addWidget(self.search_input)
        
        self.search_btn = QPushButton("Search")
        self.search_btn.setCursor(HAND_CURSOR)
        self.search_btn.clicked.connect(self.perform_search)
        self.search_btn.setStyleSheet("""
            QPushButton {
                background-color: #89b4fa;
                color: #11111b;
                border: none;
                border-radius: 4px;
                padding: 6px 12px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #b4befe;
            }
        """)
        search_layout.addWidget(self.search_btn)
        layout.addLayout(search_layout)
        
        # Results List
        self.results_list = QListWidget()
        self.results_list.setStyleSheet("""
            QListWidget {
                background-color: #252538;
                border: 2px solid #313244;
                border-radius: 6px;
                padding: 5px;
                color: #cdd6f4;
            }
            QListWidget::item {
                padding: 8px;
                border-bottom: 1px solid #1e1e2e;
            }
            QListWidget::item:selected {
                background-color: #2d3149;
                color: #89b4fa;
                border-radius: 4px;
            }
        """)
        self.results_list.itemDoubleClicked.connect(self.on_item_double_clicked)
        layout.addWidget(self.results_list)
        
        # Bottom Buttons
        btn_layout = QHBoxLayout()
        
        self.install_btn = QPushButton("Install Selected")
        self.install_btn.setCursor(HAND_CURSOR)
        self.install_btn.clicked.connect(self.on_install_clicked)
        self.install_btn.setStyleSheet("""
            QPushButton {
                background-color: #a6e3a1;
                color: #11111b;
                border: none;
                border-radius: 4px;
                padding: 8px 16px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #94e2d5;
            }
        """)
        btn_layout.addWidget(self.install_btn)
        
        cancel_btn = QPushButton("Cancel")
        cancel_btn.setCursor(HAND_CURSOR)
        cancel_btn.clicked.connect(self.reject)
        cancel_btn.setStyleSheet("""
            QPushButton {
                background-color: #313244;
                color: #cdd6f4;
                border: none;
                border-radius: 4px;
                padding: 8px 16px;
            }
            QPushButton:hover {
                background-color: #45475a;
            }
        """)
        btn_layout.addWidget(cancel_btn)
        
        layout.addLayout(btn_layout)
        
        # Default query
        self.search_input.setText("kokoro")
        self.perform_search()
        
    def perform_search(self):
        query = self.search_input.text().strip()
        if not query:
            return
            
        self.search_btn.setEnabled(False)
        self.search_btn.setText("Searching...")
        
        self.search_thread = HFSearchThread(query)
        self.search_thread.results_signal.connect(self.on_search_results)
        self.search_thread.start()
        
    def on_search_results(self, results, error):
        self.search_btn.setEnabled(True)
        self.search_btn.setText("Search")
        
        self.results_list.clear()
        if error:
            QMessageBox.critical(self, "Search Error", f"Failed to search Hugging Face:\n{error}")
            return
            
        if not results:
            self.results_list.addItem("No models found matching query.")
            return
            
        for repo_id in results:
            self.results_list.addItem(repo_id)
            
    def on_item_double_clicked(self, item):
        repo_id = item.text()
        if repo_id and repo_id != "No models found matching query.":
            self.selected_repo = repo_id
            self.accept()
            
    def on_install_clicked(self):
        selected_items = self.results_list.selectedItems()
        if not selected_items:
            QMessageBox.warning(self, "Selection Required", "Please select a model from the list to install.")
            return
            
        repo_id = selected_items[0].text()
        if repo_id and repo_id != "No models found matching query.":
            self.selected_repo = repo_id
            self.accept()

class ModelCard(QFrame):
    def __init__(self, repo_id, name, is_active, is_selected, on_click_callback, parent=None):
        super().__init__(parent)
        self.repo_id = repo_id
        self.is_active = is_active
        self.is_selected = is_selected
        self.on_click_callback = on_click_callback
        self.setObjectName("ModelCard")
        self.setFixedSize(135, 65)
        self.setCursor(HAND_CURSOR)
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(2)
        
        # Display name
        display_name = name.split("/")[-1]
        if len(display_name) > 15:
            display_name = display_name[:12] + "..."
            
        self.name_lbl = QLabel(display_name)
        self.name_lbl.setStyleSheet("font-weight: bold; font-size: 12px; color: #89b4fa; background: transparent; border: none;")
        self.name_lbl.setToolTip(name)
        
        status_text = "Running" if is_active else "Downloaded"
        self.status_lbl = QLabel(status_text)
        status_color = "#a6e3a1" if is_active else "#a6adc8"
        self.status_lbl.setStyleSheet(f"font-size: 9px; color: {status_color}; background: transparent; border: none;")
        
        layout.addWidget(self.name_lbl)
        layout.addWidget(self.status_lbl)
        layout.addStretch()
        
        self.update_style()
        
    def set_selected(self, is_selected):
        self.is_selected = is_selected
        self.update_style()
        
    def update_style(self):
        if self.is_selected:
            self.setStyleSheet("""
                #ModelCard {
                    background-color: #2d3149;
                    border: 2px solid #89b4fa;
                    border-radius: 8px;
                }
            """)
        else:
            self.setStyleSheet("""
                #ModelCard {
                    background-color: #252538;
                    border: 2px solid #313244;
                    border-radius: 8px;
                }
                #ModelCard:hover {
                    background-color: #2e2e3f;
                    border-color: #45475a;
                }
            """)
            
    def mousePressEvent(self, event):
        if event.button() == LEFT_BUTTON:
            self.on_click_callback(self.repo_id)

class AddModelCard(QFrame):
    def __init__(self, on_click_callback, parent=None):
        super().__init__(parent)
        self.on_click_callback = on_click_callback
        self.setObjectName("AddModelCard")
        self.setFixedSize(135, 65)
        self.setCursor(HAND_CURSOR)
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setAlignment(ALIGN_CENTER)
        
        self.lbl = QLabel("+ Install Model")
        self.lbl.setStyleSheet("font-weight: bold; font-size: 11px; color: #a6e3a1; background: transparent; border: none;")
        layout.addWidget(self.lbl)
        
        self.setStyleSheet("""
            #AddModelCard {
                background-color: #1e1e2e;
                border: 2px dashed #45475a;
                border-radius: 8px;
            }
            #AddModelCard:hover {
                background-color: #252538;
                border-color: #a6e3a1;
            }
        """)
        
    def mousePressEvent(self, event):
        if event.button() == LEFT_BUTTON:
            self.on_click_callback()

class VoiceCard(QFrame):
    def __init__(self, voice_id, name, desc, is_active, on_click_callback, parent=None):
        super().__init__(parent)
        self.voice_id = voice_id
        self.is_active = is_active
        self.on_click_callback = on_click_callback
        self.setObjectName("VoiceCard")
        self.setCursor(HAND_CURSOR)
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(15, 12, 15, 12)
        layout.setSpacing(4)
        
        self.name_lbl = QLabel(name)
        self.name_lbl.setStyleSheet("font-weight: bold; font-size: 14px; color: #89b4fa; background: transparent; border: none;")
        
        self.desc_lbl = QLabel(desc)
        self.desc_lbl.setWordWrap(True)
        self.desc_lbl.setStyleSheet("font-size: 11px; color: #a6adc8; background: transparent; border: none;")
        
        layout.addWidget(self.name_lbl)
        layout.addWidget(self.desc_lbl)
        
        self.update_style()
        
    def set_active(self, is_active):
        self.is_active = is_active
        self.update_style()
        
    def update_style(self):
        if self.is_active:
            self.setStyleSheet("""
                #VoiceCard {
                    background-color: #2d3149;
                    border: 2px solid #a6e3a1;
                    border-radius: 8px;
                }
            """)
        else:
            self.setStyleSheet("""
                #VoiceCard {
                    background-color: #252538;
                    border: 2px solid #313244;
                    border-radius: 8px;
                }
                #VoiceCard:hover {
                    background-color: #2e2e3f;
                    border-color: #45475a;
                }
            """)
            
    def mousePressEvent(self, event):
        if event.button() == LEFT_BUTTON:
            self.on_click_callback(self.voice_id)

class KokoroVoiceSelector(QWidget):
    def __init__(self, app_instance):
        super().__init__()
        self.app_instance = app_instance
        self.model_cards = {}
        self.voice_cards = {}
        self.selected_repo = get_current_repo()
        self.init_ui()

    def init_ui(self):
        self.setWindowTitle("Kokoro TTS Control")
        self.setFixedSize(510, 640)
        self.setWindowFlags(Qt.WindowType.Window | Qt.WindowType.CustomizeWindowHint | Qt.WindowType.WindowTitleHint | Qt.WindowType.WindowCloseButtonHint)
        
        # Style sheet definition
        self.style_rules = """
            QWidget {
                background-color: #1e1e2e;
                color: #cdd6f4;
                font-family: 'Inter', 'Segoe UI', sans-serif;
            }
            QLabel#title {
                font-size: 20px;
                font-weight: bold;
                color: #89b4fa;
                margin-bottom: 2px;
            }
            QLabel#subtitle {
                font-size: 11px;
                color: #a6adc8;
                margin-bottom: 5px;
            }
            QLabel#section-title {
                font-size: 12px;
                font-weight: bold;
                color: #a6adc8;
                margin-top: 5px;
                margin-bottom: 5px;
            }
            QPushButton#done-btn {
                background-color: #89b4fa;
                color: #11111b;
                border: none;
                border-radius: 6px;
                padding: 10px;
                font-weight: bold;
                font-size: 13px;
                margin-top: 5px;
            }
            QPushButton#done-btn:hover {
                background-color: #b4befe;
            }
            QPushButton#update-btn {
                background-color: #a6e3a1;
                color: #11111b;
                border: none;
                border-radius: 6px;
                padding: 10px;
                font-weight: bold;
                font-size: 13px;
                margin-top: 10px;
            }
            QPushButton#update-btn:hover {
                background-color: #94e2d5;
            }
            QPushButton#update-btn:disabled {
                background-color: #45475a;
                color: #7f849c;
            }
            QComboBox {
                background-color: #252538;
                border: 2px solid #313244;
                border-radius: 6px;
                padding: 8px;
                color: #cdd6f4;
            }
            QLineEdit {
                background-color: #252538;
                border: 2px solid #313244;
                border-radius: 6px;
                padding: 8px;
                color: #cdd6f4;
            }
        """
        self.setStyleSheet(self.style_rules)

        # Tab Widget container
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(0, 0, 0, 0)
        
        self.tabs = QTabWidget()
        self.tabs.setStyleSheet("""
            QTabWidget::pane {
                border: none;
                background-color: #1e1e2e;
            }
            QTabBar::tab {
                background-color: #181825;
                color: #cdd6f4;
                padding: 12px;
                font-weight: bold;
            }
            QTabBar::tab:selected {
                background-color: #1e1e2e;
                color: #89b4fa;
                border-bottom: 2px solid #89b4fa;
            }
        """)
        
        # --- TAB 1: Selector View ---
        selector_tab = QWidget()
        selector_layout = QVBoxLayout(selector_tab)
        selector_layout.setContentsMargins(20, 20, 20, 20)
        selector_layout.setSpacing(10)
        
        title = QLabel("Kokoro TTS Control")
        title.setObjectName("title")
        selector_layout.addWidget(title)
        
        subtitle = QLabel("Choose voice & model repository:")
        subtitle.setObjectName("subtitle")
        selector_layout.addWidget(subtitle)

        # Models section title
        model_sec_title = QLabel("Local Model Repositories:")
        model_sec_title.setObjectName("section-title")
        selector_layout.addWidget(model_sec_title)

        model_scroll = QScrollArea()
        model_scroll.setWidgetResizable(True)
        model_scroll.setHorizontalScrollBarPolicy(SCROLL_NEEDED)
        model_scroll.setVerticalScrollBarPolicy(SCROLL_OFF)
        model_scroll.setFixedHeight(95)
        model_scroll.setStyleSheet("""
            QScrollArea {
                border: none;
                background-color: transparent;
            }
            QScrollBar:horizontal {
                border: none;
                background-color: #1e1e2e;
                height: 6px;
                margin: 0px;
            }
            QScrollBar::handle:horizontal {
                background-color: #313244;
                min-width: 20px;
                border-radius: 3px;
            }
        """)

        self.model_container = QWidget()
        self.model_container.setStyleSheet("background-color: transparent;")
        self.model_layout = QHBoxLayout(self.model_container)
        self.model_layout.setContentsMargins(0, 0, 0, 0)
        self.model_layout.setSpacing(8)
        
        self.refresh_models_list()
        
        model_scroll.setWidget(self.model_container)
        selector_layout.addWidget(model_scroll)

        # Separator
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setFrameShadow(QFrame.Shadow.Sunken)
        sep.setStyleSheet("background-color: #313244; margin-top: 2px; margin-bottom: 2px;")
        selector_layout.addWidget(sep)

        # Voices section title + Search Filter input
        voice_sec_layout = QHBoxLayout()
        voice_sec_title = QLabel("Available Voices for Selected Model:")
        voice_sec_title.setObjectName("section-title")
        voice_sec_layout.addWidget(voice_sec_title)
        
        self.voice_search_filter = QLineEdit()
        self.voice_search_filter.setPlaceholderText("Search voices...")
        self.voice_search_filter.setStyleSheet("""
            QLineEdit {
                background-color: #252538;
                border: 1px solid #313244;
                border-radius: 4px;
                padding: 4px 8px;
                color: #cdd6f4;
                font-size: 11px;
                max-width: 150px;
                height: 18px;
            }
        """)
        self.voice_search_filter.textChanged.connect(self.filter_voices)
        voice_sec_layout.addWidget(self.voice_search_filter, 0, Qt.AlignmentFlag.AlignRight)
        selector_layout.addLayout(voice_sec_layout)

        self.voice_scroll = QScrollArea()
        self.voice_scroll.setWidgetResizable(True)
        self.voice_scroll.setHorizontalScrollBarPolicy(SCROLL_OFF)
        self.voice_scroll.setVerticalScrollBarPolicy(SCROLL_NEEDED)
        self.voice_scroll.setStyleSheet("""
            QScrollArea {
                border: none;
                background-color: transparent;
            }
            QScrollBar:vertical {
                border: none;
                background-color: #1e1e2e;
                width: 6px;
                margin: 0px;
            }
            QScrollBar::handle:vertical {
                background-color: #313244;
                min-height: 20px;
                border-radius: 3px;
            }
        """)

        self.voice_scroll_content = QWidget()
        self.voice_scroll_content.setStyleSheet("background-color: transparent;")
        self.voice_layout = QVBoxLayout(self.voice_scroll_content)
        self.voice_layout.setContentsMargins(0, 0, 5, 0)
        self.voice_layout.setSpacing(8)
        
        self.refresh_voice_list()
        
        self.voice_scroll.setWidget(self.voice_scroll_content)
        selector_layout.addWidget(self.voice_scroll)

        # Separator
        sep2 = QFrame()
        sep2.setFrameShape(QFrame.Shape.HLine)
        sep2.setFrameShadow(QFrame.Shadow.Sunken)
        sep2.setStyleSheet("background-color: #313244; margin-top: 2px; margin-bottom: 2px;")
        selector_layout.addWidget(sep2)

        # Done button
        done_btn = QPushButton("Done")
        done_btn.setObjectName("done-btn")
        done_btn.setCursor(HAND_CURSOR)
        done_btn.clicked.connect(self.on_done_clicked)
        selector_layout.addWidget(done_btn)
        
        if not self.app_instance.tray_available:
            hint_lbl = QLabel(
                "Tip: To run this app persistently in your system tray, "
                "install the 'AppIndicator' extension."
            )
            hint_lbl.setWordWrap(True)
            hint_lbl.setStyleSheet("font-size: 9px; color: #fab387; margin-top: 2px; line-height: 1.1;")
            selector_layout.addWidget(hint_lbl)

        # --- TAB 2: Blender View ---
        blender_tab = QWidget()
        blender_layout = QVBoxLayout(blender_tab)
        blender_layout.setContentsMargins(25, 25, 25, 25)
        blender_layout.setSpacing(12)
        
        blender_title = QLabel("Voice Blender")
        blender_title.setObjectName("title")
        blender_layout.addWidget(blender_title)
        
        blender_sub = QLabel("Blend two speaker profiles to create a unique custom voice:")
        blender_sub.setObjectName("subtitle")
        blender_layout.addWidget(blender_sub)
        
        blender_layout.addWidget(QLabel("Voice A (Base):"))
        self.blend_voice_a = QComboBox()
        blender_layout.addWidget(self.blend_voice_a)
        
        blender_layout.addWidget(QLabel("Voice B (Modifier):"))
        self.blend_voice_b = QComboBox()
        blender_layout.addWidget(self.blend_voice_b)
        
        # Ratio controls
        ratio_lbl_layout = QHBoxLayout()
        ratio_lbl_layout.addWidget(QLabel("Ratio (A / B):"))
        self.ratio_val_lbl = QLabel("50% / 50%")
        self.ratio_val_lbl.setStyleSheet("font-weight: bold; color: #89b4fa;")
        ratio_lbl_layout.addWidget(self.ratio_val_lbl, 0, Qt.AlignmentFlag.AlignRight)
        blender_layout.addLayout(ratio_lbl_layout)
        
        self.ratio_slider = QSlider(SLIDER_ORIENT)
        self.ratio_slider.setRange(0, 100)
        self.ratio_slider.setValue(50)
        self.ratio_slider.valueChanged.connect(self.on_ratio_changed)
        blender_layout.addWidget(self.ratio_slider)
        
        blender_layout.addWidget(QLabel("Blended Voice Name:"))
        self.blend_name_input = QLineEdit()
        self.blend_name_input.setPlaceholderText("e.g. george_michael_blend")
        blender_layout.addWidget(self.blend_name_input)
        
        blender_layout.addStretch()
        
        self.blend_btn = QPushButton("Blend & Save Custom Voice")
        self.blend_btn.setObjectName("update-btn")
        self.blend_btn.setCursor(HAND_CURSOR)
        self.blend_btn.clicked.connect(self.blend_and_save_voice)
        blender_layout.addWidget(self.blend_btn)

        # Populating blender combos
        self.refresh_blender_combos()

        # Add tabs to root
        self.tabs.addTab(selector_tab, "Selector")
        self.tabs.addTab(blender_tab, "Blender")
        root_layout.addWidget(self.tabs)
        self.setLayout(root_layout)

    def refresh_models_list(self):
        while self.model_layout.count():
            item = self.model_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self.model_cards.clear()
        
        downloaded = get_downloaded_models()
        active_repo = get_current_repo()
        
        for repo_id in downloaded:
            card = ModelCard(
                repo_id, 
                repo_id, 
                repo_id == active_repo, 
                repo_id == self.selected_repo, 
                self.on_model_selected,
                self.model_container
            )
            self.model_layout.addWidget(card)
            self.model_cards[repo_id] = card
            
        add_card = AddModelCard(self.show_install_dialog, self.model_container)
        self.model_layout.addWidget(add_card)
        self.model_layout.addStretch(1)

    def refresh_voice_list(self):
        while self.voice_layout.count():
            item = self.voice_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self.voice_cards.clear()
        
        voices = get_voices_for_model(self.selected_repo)
        current_default_voice = self.app_instance.get_current_default()
        active_repo = get_current_repo()
        
        query = self.voice_search_filter.text().strip().lower() if hasattr(self, 'voice_search_filter') else ""
        
        for voice_info in voices:
            voice_id = voice_info["id"]
            is_active = (self.selected_repo == active_repo and voice_id == current_default_voice)
            
            card = VoiceCard(
                voice_id,
                voice_info["name"],
                voice_info["desc"],
                is_active,
                lambda vid=voice_id: self.app_instance.activate_model_and_voice(self.selected_repo, vid),
                self.voice_scroll_content
            )
            
            if query and query not in voice_id.lower() and query not in voice_info["name"].lower():
                card.setVisible(False)
                
            self.voice_layout.addWidget(card)
            self.voice_cards[voice_id] = card
            
        self.voice_layout.addStretch(1)

    def refresh_blender_combos(self):
        self.blend_voice_a.clear()
        self.blend_voice_b.clear()
        
        # Populate with standard voices
        voices = [
            ("bm_george", "George (British Male)"),
            ("bm_lewis", "Lewis (British Male)"),
            ("bm_fable", "Fable (British Male)"),
            ("bm_daniel", "Daniel (British Male)"),
            ("bf_emma", "Emma (British Female)"),
            ("bf_isabella", "Isabella (British Female)"),
            ("bf_lily", "Lily (British Female)"),
            ("am_michael", "Michael (American Male)"),
            ("am_adam", "Adam (American Male)"),
            ("af_heart", "Heart (American Female)"),
            ("af_bella", "Bella (American Female)"),
            ("af_sarah", "Sarah (American Female)"),
            ("af_nicole", "Nicole (American Female)"),
            ("af_sky", "Sky (American Female)")
        ]
        for vid, name in voices:
            self.blend_voice_a.addItem(name, vid)
            self.blend_voice_b.addItem(name, vid)
        
        self.blend_voice_a.setCurrentIndex(0) # George
        self.blend_voice_b.setCurrentIndex(7) # Michael

    def filter_voices(self):
        query = self.voice_search_filter.text().strip().lower()
        for voice_id, card in self.voice_cards.items():
            card.setVisible(query in voice_id.lower() or query in card.name_lbl.text().lower())

    def on_model_selected(self, repo_id):
        self.selected_repo = repo_id
        for rid, card in self.model_cards.items():
            card.set_selected(rid == repo_id)
        self.refresh_voice_list()

    def on_ratio_changed(self, val):
        ratio_b = val
        ratio_a = 100 - val
        self.ratio_val_lbl.setText(f"{ratio_a}% / {ratio_b}%")

    def show_install_dialog(self):
        dialog = InstallModelDialog(self)
        if dialog.exec() == ACCEPTED:
            repo_id = dialog.selected_repo
            if repo_id:
                self.progress_dialog = QProgressDialog("Downloading model repository from Hugging Face...\nThis may take a moment depending on your network.", None, 0, 0, self)
                self.progress_dialog.setWindowTitle("Installing Model")
                self.progress_dialog.setWindowModality(Qt.WindowModality.WindowModal)
                self.progress_dialog.show()
                
                self.thread = ModelUpdaterThread(repo_id)
                self.thread.finished_signal.connect(self.on_update_finished)
                self.thread.start()

    def on_update_finished(self, success, message):
        if hasattr(self, 'progress_dialog') and self.progress_dialog:
            self.progress_dialog.close()
            
        if success:
            QMessageBox.information(self, "Installation Succeeded", message)
            self.selected_repo = self.thread.repo_id
            subprocess.run(["systemctl", "--user", "restart", "kokoro.service"])
        else:
            QMessageBox.critical(self, "Installation Failed", message)
            
        self.refresh_models_list()
        self.refresh_voice_list()

    def blend_and_save_voice(self):
        name = self.blend_name_input.text().strip().lower()
        name = re.sub(r'[^a-z0-9_]', '', name.replace(" ", "_"))
        if not name:
            QMessageBox.warning(self, "Invalid Name", "Please enter a valid name using alphanumeric characters or underscores.")
            return
            
        voice_a = self.blend_voice_a.itemData(self.blend_voice_a.currentIndex())
        voice_b = self.blend_voice_b.itemData(self.blend_voice_b.currentIndex())
        ratio = self.ratio_slider.value()
        
        self.blend_btn.setEnabled(False)
        self.blend_btn.setText("Blending Voice...")
        
        self.blend_progress = QProgressDialog(f"Blending {voice_a} ({100-ratio}%) and {voice_b} ({ratio}%)\nWriting speaker embedding tensor to file...", None, 0, 0, self)
        self.blend_progress.setWindowTitle("Blending Voices")
        self.blend_progress.setWindowModality(Qt.WindowModality.WindowModal)
        self.blend_progress.show()
        
        self.blend_thread = VoiceBlenderThread(voice_a, voice_b, ratio, name)
        self.blend_thread.finished_signal.connect(self.on_blend_finished)
        self.blend_thread.start()

    def on_blend_finished(self, success, message):
        if hasattr(self, 'blend_progress') and self.blend_progress:
            self.blend_progress.close()
            
        self.blend_btn.setEnabled(True)
        self.blend_btn.setText("Blend & Save Custom Voice")
        
        if success:
            QMessageBox.information(self, "Success", message)
            self.blend_name_input.clear()
            self.refresh_voice_list()
            self.tabs.setCurrentIndex(0) # Selector tab
        else:
            QMessageBox.critical(self, "Blending Failed", message)

    def show_restart_loader(self, repo_id, voice_id):
        self.setEnabled(False)
        self.restart_dialog = QProgressDialog(
            f"Loading model: {repo_id}\nVoice: {voice_id}\n\nLoading neural network weights into memory, please wait...", 
            None, 0, 0, self
        )
        self.restart_dialog.setWindowTitle("Loading Model & Voice")
        self.restart_dialog.setWindowModality(Qt.WindowModality.WindowModal)
        self.restart_dialog.show()
        
        self.restart_thread = ServiceRestarterThread(repo_id, voice_id)
        self.restart_thread.finished_signal.connect(self.on_restart_finished)
        self.restart_thread.start()

    def on_restart_finished(self, success, message):
        if hasattr(self, 'restart_dialog') and self.restart_dialog:
            self.restart_dialog.close()
        self.setEnabled(True)
        
        if success:
            if self.app_instance.tray_available:
                self.app_instance.tray_icon.showMessage(
                    "Kokoro TTS Ready",
                    "The TTS engine has finished loading weights and is ready to be used!",
                    QSystemTrayIcon.MessageIcon.Information,
                    4000
                )
            else:
                QMessageBox.information(self, "System Ready", "Kokoro TTS is fully loaded and ready to use!")
        else:
            QMessageBox.warning(self, "Restart Warning", message)
            
        self.refresh_models_list()
        self.refresh_voice_list()
        self.app_instance.update_menu()

    def on_done_clicked(self):
        if self.app_instance.tray_available:
            self.hide()
        else:
            QApplication.instance().quit()

    def closeEvent(self, event):
        if self.app_instance.tray_available:
            event.ignore()
            self.hide()
        else:
            event.accept()

class KokoroTrayApp:
    def __init__(self):
        self.tray_available = QSystemTrayIcon.isSystemTrayAvailable()
        self.tray_icon = QSystemTrayIcon()
        self.tray_icon.setIcon(QIcon.fromTheme("audio-volume-high", QIcon.fromTheme("audio-x-generic")))
        self.tray_icon.setToolTip("Kokoro TTS Selector")
        
        if self.tray_available:
            self.menu = QMenu()
            self.update_menu()
            self.tray_icon.setContextMenu(self.menu)
            self.tray_icon.show()
            self.tray_icon.activated.connect(self.on_tray_activated)
        else:
            print("System tray is not available on this desktop. Running in window-only mode.", file=sys.stderr)
        
        self.window = KokoroVoiceSelector(self)
        self.window.show()

    def on_tray_activated(self, reason):
        if reason in (QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick):
            if self.window.isVisible():
                self.window.hide()
            else:
                self.window.show()
                self.window.raise_()
                self.window.activateWindow()

    def get_current_default(self):
        if not os.path.exists(CONFIG_PATH):
            return "bm_george"
        try:
            with open(CONFIG_PATH, "r") as f:
                content = f.read()
            match = re.search(r'^\s*DefaultVoice\s+"([^"]+)"', content, re.MULTILINE)
            if match:
                return match.group(1)
        except Exception as e:
            print(f"Error reading config: {e}", file=sys.stderr)
        return "bm_george"

    def activate_model_and_voice(self, repo_id, voice_id):
        self.window.show_restart_loader(repo_id, voice_id)

    def update_menu(self):
        self.menu.clear()
        
        current_default = self.get_current_default()
        active_repo = get_current_repo()
        
        show_action = QAction("Open Selector Window", self.menu)
        show_action.triggered.connect(lambda: (self.window.show(), self.window.raise_(), self.window.activateWindow()))
        self.menu.addAction(show_action)
        self.menu.addSeparator()
        
        voices = get_voices_for_model(active_repo)
        for voice_info in voices:
            voice_id = voice_info["id"]
            action = QAction(f"{voice_info['name']} ({active_repo.split('/')[-1]})", self.menu)
            action.setCheckable(True)
            if voice_id == current_default:
                action.setChecked(True)
            action.triggered.connect(lambda checked, vid=voice_id: self.activate_model_and_voice(active_repo, vid))
            self.menu.addAction(action)
            
        self.menu.addSeparator()
        
        install_action = QAction("+ Install New Model...", self.menu)
        install_action.triggered.connect(lambda: (self.window.show(), self.window.raise_(), self.window.show_install_dialog()))
        self.menu.addAction(install_action)
        self.menu.addSeparator()
        
        quit_action = QAction("Quit", self.menu)
        quit_action.triggered.connect(QApplication.instance().quit)
        self.menu.addAction(quit_action)

def main():
    app = QApplication(sys.argv)
    tray = KokoroTrayApp()
    
    if not tray.tray_available:
        app.setQuitOnLastWindowClosed(True)
    else:
        app.setQuitOnLastWindowClosed(False)
        
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
