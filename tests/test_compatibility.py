import sys

import DSS
from aqi_exports import ReportExportJob as LegacyReportExportJob

from air_quality_index import ReportExportJob


def test_legacy_export_import_points_to_the_package_implementation():
    assert LegacyReportExportJob is ReportExportJob


def test_legacy_app_module_import_does_not_start_the_gui():
    assert callable(DSS.main)
    assert "air_quality_index.app" not in sys.modules
