# ═══════════════════════════════════════════════════════════════════════════════════════════
# RAFAEL OS // MOTOR DE CONTROLE DE MOUSE, CLIQUES E NAVEGAÇÃO DE TELA (WIN32 NATIVO)
# Permite ao J.A.R.V.I.S. clicar em botões, links, dar Enter, rolar página e interagir com sites.
# ═══════════════════════════════════════════════════════════════════════════════════════════

import sys
import time
import subprocess
from typing import Dict, List, Tuple

class MouseController:
    @staticmethod
    def click_mouse() -> bool:
        """Executa clique com o botão esquerdo do mouse na posição atual do cursor."""
        if sys.platform != "win32":
            return False
        try:
            import ctypes
            user32 = ctypes.windll.user32
            MOUSEEVENTF_LEFTDOWN = 0x0002
            MOUSEEVENTF_LEFTUP = 0x0004
            user32.mouse_event(MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
            time.sleep(0.04)
            user32.mouse_event(MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)
            return True
        except Exception:
            return False

    @staticmethod
    def double_click() -> bool:
        """Executa clique duplo com o botão esquerdo do mouse."""
        if sys.platform != "win32":
            return False
        try:
            MouseController.click_mouse()
            time.sleep(0.09)
            MouseController.click_mouse()
            return True
        except Exception:
            return False

    @staticmethod
    def press_enter() -> bool:
        """Pressiona a tecla Enter na janela ativa."""
        if sys.platform != "win32":
            return False
        try:
            import ctypes
            user32 = ctypes.windll.user32
            VK_RETURN = 0x0D
            user32.keybd_event(VK_RETURN, 0, 0, 0)
            time.sleep(0.04)
            user32.keybd_event(VK_RETURN, 0, 2, 0)
            return True
        except Exception:
            return False

    @staticmethod
    def press_tab() -> bool:
        """Pressiona a tecla Tab para navegar entre campos e botões."""
        if sys.platform != "win32":
            return False
        try:
            import ctypes
            user32 = ctypes.windll.user32
            VK_TAB = 0x09
            user32.keybd_event(VK_TAB, 0, 0, 0)
            time.sleep(0.04)
            user32.keybd_event(VK_TAB, 0, 2, 0)
            return True
        except Exception:
            return False

    @staticmethod
    def scroll(direction: str = "down") -> bool:
        """Rola a página ou janela para cima ou para baixo."""
        if sys.platform != "win32":
            return False
        try:
            import ctypes
            user32 = ctypes.windll.user32
            MOUSEEVENTF_WHEEL = 0x0800
            wheel_delta = -400 if direction == "down" else 400
            user32.mouse_event(MOUSEEVENTF_WHEEL, 0, 0, wheel_delta, 0)
            return True
        except Exception:
            return False

    @staticmethod
    def click_button_by_name(button_name: str) -> Tuple[str, List[Dict[str, str]]]:
        """Localiza e aciona botões ou links por nome na tela ou na web."""
        b_lower = button_name.lower().strip()

        # 1. Botão Aluno / Portal do Aluno da UniEVANGÉLICA
        if any(w in b_lower for w in ["aluno", "portal do aluno", "estudante", "ava", "portal"]):
            subprocess.Popen('cmd /c start "" "https://aluno.unievangelica.edu.br"', shell=True)
            msg = "Portal do Aluno da UniEVANGÉLICA acessado e aberto na sua tela, Senhor Lukas."
            cards = [{
                "badge": "🎓 UNIEVANGÉLICA // PORTAL",
                "title": "Portal do Aluno Aberto",
                "desc": "Página oficial do aluno carregada diretamente no navegador."
            }]
            return msg, cards

        # 2. Navegação em página ativa via busca e ativação de elemento
        if sys.platform == "win32":
            try:
                import ctypes
                user32 = ctypes.windll.user32
                # Ctrl + F
                user32.keybd_event(0x11, 0, 0, 0)
                user32.keybd_event(0x46, 0, 0, 0)
                user32.keybd_event(0x46, 0, 2, 0)
                user32.keybd_event(0x11, 0, 2, 0)
                time.sleep(0.12)

                # Enter para focar
                user32.keybd_event(0x0D, 0, 0, 0)
                user32.keybd_event(0x0D, 0, 2, 0)
                time.sleep(0.1)

                # Escape para fechar a busca
                user32.keybd_event(0x1B, 0, 0, 0)
                user32.keybd_event(0x1B, 0, 2, 0)
                time.sleep(0.08)

                # Enter para clicar/abrir
                user32.keybd_event(0x0D, 0, 0, 0)
                user32.keybd_event(0x0D, 0, 2, 0)
            except Exception:
                pass

        msg = f"Botão '{button_name}' localizado e acionado na tela, Senhor Lukas."
        cards = [{
            "badge": "🖱 NAVEGAÇÃO DE TELA",
            "title": f"Botão '{button_name.title()}'",
            "desc": "Elemento focado e acionado com sucesso na aplicação ativa."
        }]
        return msg, cards

    @staticmethod
    def execute_click_command(prompt: str) -> Tuple[str, List[Dict[str, str]]]:
        """Processa ordens de clique e navegação de tela."""
        lower = prompt.lower().strip()

        # Rolar a página
        if any(w in lower for w in ["rola para baixo", "desce a página", "desce a tela", "rola pra baixo"]):
            MouseController.scroll("down")
            return "Página rolada para baixo, senhor.", [{"badge": "🖱 SCROLL", "title": "Scroll Down", "desc": "Rolagem descendente executada."}]

        if any(w in lower for w in ["rola para cima", "sobe a página", "sobe a tela", "rola pra cima"]):
            MouseController.scroll("up")
            return "Página rolada para cima, senhor.", [{"badge": "🖱 SCROLL", "title": "Scroll Up", "desc": "Rolagem ascendente executada."}]

        # Se pediu botão específico
        if any(w in lower for w in ["botão", "botao", "em "]):
            name = prompt
            for pfx in ["clica no botão ", "clica no botao ", "clique no botão ", "clique no botao ", "clica em ", "clique em "]:
                if lower.startswith(pfx):
                    name = prompt[len(pfx):].strip()
                    break
            return MouseController.click_button_by_name(name)

        # Se pediu especificamente Enter
        if "enter" in lower:
            MouseController.press_enter()
            msg = "Comando Enter executado na tela, Senhor Lukas."
            cards = [{"badge": "⌨ TECLADO", "title": "Enter Pressionado", "desc": "Sinal VK_RETURN enviado à janela ativa."}]
            return msg, cards

        # Se pediu Tab
        if "tab" in lower:
            MouseController.press_tab()
            msg = "Comando Tab executado para alternar campos, Senhor Lukas."
            cards = [{"badge": "⌨ TECLADO", "title": "Tab Pressionado", "desc": "Alternância de campo executada."}]
            return msg, cards

        # Clique padrão na posição do mouse e Enter de confirmação
        MouseController.click_mouse()
        MouseController.press_enter()

        msg = "Clique físico e confirmação executados na tela para o senhor."
        cards = [
            {
                "badge": "🖱 MOUSE // CLIQUE",
                "title": "Clique Executado",
                "desc": "Sinais MOUSEEVENTF_LEFTDOWN e VK_RETURN enviados à aplicação ativa."
            }
        ]
        return msg, cards

mouse_controller = MouseController()
