from punch_clock.modules.exports.application.requests.export_params import ExportParams
from punch_clock.modules.reports.application.requests.balances_params import BalancesParams


class BalancesExportParams(BalancesParams, ExportParams):
    pass
