from streamlit.testing.v1 import AppTest

from src.config import ROOT


def test_ui_submission_examples_and_session_analytics():
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
    assert not app.exception
    app.selectbox(key="example").select("Reset a password").run()
    assert "reset" in app.text_area(key="message").value
    next(button for button in app.button if button.label == "Analyze request").click().run()
    assert not app.exception
    result = app.session_state["result"]
    assert result.category == "Account" and result.sources
    assert len(app.session_state["history"]) == 1
    assert any(metric.label == "Requests this session" and metric.value == "1" for metric in app.metric)
    next(button for button in app.button if button.label == "Rebuild knowledge index").click().run()
    assert not app.exception
    assert any("ready" in success.value for success in app.success)
    next(button for button in app.button if button.label == "Clear session results").click().run()
    assert len(app.session_state["history"]) == 0


def test_empty_input_has_professional_error():
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
    next(button for button in app.button if button.label == "Analyze request").click().run()
    assert not app.exception
    assert any("Enter a customer message" in error.value for error in app.error)
