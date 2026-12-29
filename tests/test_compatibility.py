import sys
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

from air_quality_index import ReportExportJob

_aqi_exports_path = Path(__file__).parents[1] / "aqi_exports.py"
_aqi_exports_spec = spec_from_file_location("aqi_exports", _aqi_exports_path)
assert _aqi_exports_spec is not None and _aqi_exports_spec.loader is not None
aqi_exports = module_from_spec(_aqi_exports_spec)
_aqi_exports_spec.loader.exec_module(aqi_exports)
LegacyReportExportJob = aqi_exports.ReportExportJob

_dss_path = Path(__file__).parents[1] / "DSS.py"
_dss_spec = spec_from_file_location("DSS", _dss_path)
assert _dss_spec is not None and _dss_spec.loader is not None
DSS = module_from_spec(_dss_spec)
_dss_spec.loader.exec_module(DSS)


def test_legacy_export_import_points_to_the_package_implementation():
    assert LegacyReportExportJob is ReportExportJob


def test_legacy_app_module_import_does_not_start_the_gui():
    assert callable(DSS.main)
    assert "air_quality_index.app" not in sys.modules

