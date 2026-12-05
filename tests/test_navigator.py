from pyramid import testing

from patzilla.navigator.views import navigator_standalone


class TestNavigatorStandalone:

    def setup_method(self):
        self.config = testing.setUp()

    def teardown_method(self):
        testing.tearDown()

    def test_navigator_standalone(self):
        request = testing.DummyRequest()
        info = navigator_standalone(request)
        assert type(info) is dict


#@pytest.mark.forked
def test_navigator_app(app_environment):
    registry = app_environment["registry"]
    assert registry.app_flavor == "minimal"


#@pytest.mark.forked
def test_navigator_web(web_environment):
    registry = web_environment["registry"]
    assert registry.app_flavor == "web"
