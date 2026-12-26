from importlib.metadata import metadata, requires
from importlib.resources import files


def test_type_checkers_see_the_annotations():
    assert files("hyperrules").joinpath("py.typed").is_file()


def test_the_package_names_its_licence_and_home():
    package = metadata("hyperrules")
    assert package["License-Expression"] == "MIT"
    assert package.get_all("License-File") == ["LICENSE"]
    assert any("github.com/gilad-rubin/hyperrules" in url for url in package.get_all("Project-URL"))


def test_yaml_is_an_extra_and_the_core_depends_on_nothing():
    assert [r.replace(" ", "").replace("'", '"') for r in requires("hyperrules")] == ['pyyaml>=6.0;extra=="yaml"']
