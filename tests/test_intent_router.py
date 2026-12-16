"""
Suíte de Validação Automatizada do Roteador Central de Intenções (server/core/intent_router.py)
e integração com server/cerebro.py, server/the_agency_orchestrator.py e Cockpit Staging Preview.

Garante:
1. 10+ casos variados de múltiplos aplicativos ("clona o youtube music", "clona o ifood", "clona o uber",
   "clona o spotify", "clona o nubank", "faz engenharia reversa no discord", "aprovar clone ifood",
   "abre o youtube music", "abre o youtube", "abre o spotify", além de módulos sob demanda e diálogo livre).
2. 100% dos pedidos de clonagem vão para CLONE_REVERSE com o alvo exato (incluindo nomes compostos como
   "youtube_music" vs "youtube") e ZERO chamadas de abertura de navegador (open_browser_allowed = False).
3. 100% dos pedidos de abertura explícita vão para OPEN_TARGET com o destino exato via longest-match-first.
4. Frases sem verbo explícito de abertura jamais abrem sites/apps.
5. Integração no Cockpit do card de revisão em Staging (Abrir Preview + print.png + Aprovar e Exportar + Refazer / Ajustar).
"""
from __future__ import annotations

from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from server.core.intent_router import IntentRouter, IntentType
from server.the_agency_orchestrator import TheAgencyOrchestrator
from server.phone_controller import PhoneController


class TestCentralIntentRouterMultiApp(unittest.TestCase):
    def test_1_ten_mandatory_multi_app_cases_and_precedence(self):
        """
        Valida os 10+ casos obrigatórios:
        - 100% dos pedidos de clonagem -> CLONE_REVERSE + alvo exato + open_browser_allowed == False
        - 100% dos pedidos de aprovação -> APPROVE_EXPORT + alvo exato + open_browser_allowed == False
        - 100% dos pedidos de abertura -> OPEN_TARGET + destino exato (longest-match-first)
        """
        clone_cases = [
            ("clona o youtube music", "YouTube Music", "youtube_music"),
            ("clona o ifood", "iFood", "ifood"),
            ("clona o uber", "Uber", "uber"),
            ("clona o spotify", "Spotify", "spotify"),
            ("clona o nubank", "Nubank", "nubank"),
            ("faz engenharia reversa no discord", "Discord", "discord"),
            ("recriar o google maps", "Google Maps", "google_maps"),
            ("fazer um app igual ao prime video", "Prime Video", "prime_video"),
            ("criar um clone do mercado livre", "Mercado Livre", "mercado_livre"),
            ("refazer clone ifood com ajuste: tema escuro neon", "iFood", "ifood"),
        ]

        for phrase, expected_name, expected_slug in clone_cases:
            with self.subTest(phrase=phrase):
                decision = IntentRouter.classify(phrase)
                self.assertEqual(decision.intent, IntentType.CLONE_REVERSE)
                self.assertEqual(decision.target_name, expected_name)
                self.assertEqual(decision.target_slug, expected_slug)
                self.assertFalse(
                    decision.open_browser_allowed,
                    f"CLONE_REVERSE jamais pode permitir abertura de navegador para: {phrase}",
                )
                self.assertIsNone(decision.target_url_or_cmd)
                # Verifica bloqueio físico em execute_open_target
                with self.assertRaises(PermissionError):
                    IntentRouter.execute_open_target(decision, allow_process_spawn=False)

                # Verifica que TheAgencyOrchestrator extrai exatamente o mesmo alvo sem colisão
                orch_meta = TheAgencyOrchestrator.extract_clean_target_and_intent(phrase)
                self.assertEqual(orch_meta["clean_entity"], expected_name)
                self.assertEqual(orch_meta["slug"], expected_slug)
                self.assertEqual(orch_meta["intent_type"], "rea_app_clone")

                # Verifica que PhoneController jamais intercepta comandos de clonagem
                self.assertIsNone(PhoneController.execute_command(phrase))

        # Caso de aprovação/exportação
        approve_cases = [
            ("aprovar clone ifood", "iFood", "ifood"),
            ("aprovar app youtube music", "YouTube Music", "youtube_music"),
            ("exportar clone spotify", "Spotify", "spotify"),
            ("aprovar aplicativo nubank", "Nubank", "nubank"),
        ]
        for phrase, expected_name, expected_slug in approve_cases:
            with self.subTest(phrase=phrase):
                decision = IntentRouter.classify(phrase)
                self.assertEqual(decision.intent, IntentType.APPROVE_EXPORT)
                self.assertEqual(decision.target_name, expected_name)
                self.assertEqual(decision.target_slug, expected_slug)
                self.assertFalse(decision.open_browser_allowed)
                self.assertIsNone(PhoneController.execute_command(phrase))

        # Casos de abertura explícita (OPEN_TARGET) com longest-match-first
        open_cases = [
            ("abre o youtube music", "YouTube Music", "youtube_music", "https://music.youtube.com"),
            ("abre o youtube", "YouTube", "youtube", "https://www.youtube.com"),
            ("abre o spotify", "Spotify", "spotify", "spotify:"),
            ("abrir o google maps", "Google Maps", "google_maps", "https://maps.google.com"),
            ("abrir o google", "Google", "google", "https://www.google.com"),
            ("acessar prime video", "Prime Video", "prime_video", "https://www.primevideo.com"),
            ("entrar no discord", "Discord", "discord", "https://discord.com/app"),
            ("ir para o ifood", "iFood", "ifood", "https://www.ifood.com.br"),
            ("abre o uber eats", "Uber Eats", "uber_eats", "https://www.ubereats.com"),
            ("abre o uber", "Uber", "uber", "https://m.uber.com"),
        ]
        for phrase, expected_name, expected_slug, expected_dest in open_cases:
            with self.subTest(phrase=phrase):
                decision = IntentRouter.classify(phrase)
                self.assertEqual(decision.intent, IntentType.OPEN_TARGET)
                self.assertEqual(decision.target_name, expected_name)
                self.assertEqual(decision.target_slug, expected_slug)
                self.assertEqual(decision.target_url_or_cmd, expected_dest)
                self.assertTrue(decision.open_browser_allowed)

                with patch("subprocess.Popen") as mock_popen:
                    spoken, cards = IntentRouter.execute_open_target(decision, allow_process_spawn=False)
                    mock_popen.assert_not_called()
                    self.assertIn(expected_name, spoken)
                    self.assertEqual(cards[0]["title"], expected_name)

    def test_2_clone_precedence_blocks_browser_even_if_open_verb_appears(self):
        """
        Garante que se a frase tiver intenção de clonagem ("clona e abre o youtube music",
        "clonar o spotify sem abrir navegador"), a precedência estrita classifica como
        CLONE_REVERSE e proíbe abertura de navegador.
        """
        collision_phrases = [
            ("clona o youtube music e abre o preview", "YouTube Music", "youtube_music"),
            ("clonar o spotify no navegador", "Spotify", "spotify"),
            ("faz engenharia reversa para abrir o discord", "Discord", "discord"),
        ]
        for phrase, expected_name, expected_slug in collision_phrases:
            with self.subTest(phrase=phrase):
                decision = IntentRouter.classify(phrase)
                self.assertEqual(decision.intent, IntentType.CLONE_REVERSE)
                self.assertEqual(decision.target_name, expected_name)
                self.assertEqual(decision.target_slug, expected_slug)
                self.assertFalse(decision.open_browser_allowed)

    def test_3_module_control_and_general_chat_never_open_sites(self):
        """
        Garante que:
        - Comandos de módulos sob demanda vão para MODULE_CONTROL;
        - Frases que apenas mencionam nomes de serviços sem verbo de abertura vão para GENERAL_CHAT
          e jamais disparam abertura de site.
        """
        mod_cases = [
            ("abrir olho de deus", "gods_eye", "start"),
            ("desligar olho de deus", "gods_eye", "stop"),
            ("ligar microfone", "microphone", "start"),
            ("desligar microfone", "microphone", "stop"),
            ("parar modulo reverse", "reverse", "stop"),
        ]
        for phrase, expected_mod, expected_act in mod_cases:
            with self.subTest(phrase=phrase):
                decision = IntentRouter.classify(phrase)
                self.assertEqual(decision.intent, IntentType.MODULE_CONTROL)
                self.assertEqual(decision.module_name, expected_mod)
                self.assertEqual(decision.module_action, expected_act)
                self.assertFalse(decision.open_browser_allowed)

        chat_phrases = [
            "qual a diferença entre o youtube music e o spotify?",
            "o ifood e o uber funcionam bem em Anápolis?",
            "como a arquitetura do nubank e do discord escala?",
            "abre uma conversa com o João no whatsapp",
        ]
        for phrase in chat_phrases:
            with self.subTest(phrase=phrase):
                decision = IntentRouter.classify(phrase)
                self.assertEqual(decision.intent, IntentType.GENERAL_CHAT)
                self.assertFalse(decision.open_browser_allowed)

    def test_4_generic_unknown_apps_and_cockpit_staging_review_card(self):
        """
        Garante que aplicativos fora do catálogo também são extraídos genericamente
        e que o Cockpit possui o card de revisão de Staging com Abrir Preview, print.png,
        Aprovar e Exportar e Refazer / Ajustar.
        """
        unknown_clone = IntentRouter.classify("clona o aplicativo Super Entrega Anápolis")
        self.assertEqual(unknown_clone.intent, IntentType.CLONE_REVERSE)
        self.assertEqual(unknown_clone.target_slug, "super_entrega_anapolis")
        self.assertFalse(unknown_clone.open_browser_allowed)

        app_js = (ROOT_DIR / "display1_core" / "js" / "app.js").read_text(encoding="utf-8")
        index_html = (ROOT_DIR / "display1_core" / "index.html").read_text(encoding="utf-8")
        self.assertIn("holo-staging-review", app_js)
        self.assertIn("Abrir Preview", app_js)
        self.assertIn("Aprovar e Exportar", app_js)
        self.assertIn("Refazer / Ajustar", app_js)
        self.assertIn("refactorStagingCloneNow", index_html)
        self.assertIn("approveAndExportCloneNow", index_html)


if __name__ == "__main__":
    unittest.main()
