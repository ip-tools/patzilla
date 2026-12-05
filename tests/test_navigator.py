def test_navigator_standalone(web_client):
    response = web_client.get("/navigator/")
    assert response.status_code == 200
    assert "var navigator_configuration" in response.text


def test_navigator_app(app_environment):
    assert app_environment["settings"].flavor == "minimal"


def test_navigator_web(web_environment):
    assert web_environment["settings"].flavor == "web"
    assert web_environment["state"].templates is not None
