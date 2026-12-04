import evalharness


def test_package_imports_and_has_version():
    assert evalharness.__version__
    assert evalharness.REPO_ROOT.joinpath("pyproject.toml").exists()
