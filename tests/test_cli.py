import sys

import pytest

from air_quality_index.cli import main


def test_help_does_not_import_or_start_the_tk_application(capsys):
    with pytest.raises(SystemExit) as error:
        main(["--help"])

    assert error.value.code == 0
    assert "--data-file" in capsys.readouterr().out
    assert "air_quality_index.app" not in sys.modules
