# Copyright (c) 2026, RTE (https://www.rte-france.com)
#
# See AUTHORS.txt
#
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at http://mozilla.org/MPL/2.0/.
#
# SPDX-License-Identifier: MPL-2.0
#
# This file is part of the Antares project.

# Mapping from a GEMS metric towards its unit
# This is needed as for now the Business Views do not provide units.
# In the future they will and once they do we will be able to remove this mapping.
UNITS_MAPPING = {
    # Areas
    "OV_COST": "Euro",
    "OP_COST": "Euro",
    "MRG_PRICE": "Euro",
    "CO2_EMIS": "Tons",
    "NH3_EMIS": "Tons",
    "SO2_EMIS": "Tons",
    "NOX_EMIS": "Tons",
    "PM2_5_EMIS": "Tons",
    "PM5_EMIS": "Tons",
    "PM10_EMIS": "Tons",
    "NMVOC_EMIS": "Tons",
    "OP1_EMIS": "Tons",
    "OP2_EMIS": "Tons",
    "OP3_EMIS": "Tons",
    "OP4_EMIS": "Tons",
    "OP5_EMIS": "Tons",
    "BALANCE": "MWh",
    "ROW_BAL": "MWh",
    "PSP": "MWh",
    "MISC_NDG": "MWh",
    "LOAD": "MWh",
    "RES_LOAD": "MWh",
    "DTG_BY_TECHNOLOGY": "MWh",
    "RES_GENERATION": "MWh",
    "H_STOR": "MWh",
    "H_PUMP": "MWh",
    "H_LEV": "%",
    "H_INFL": "MWh",
    "H_OVFL": "MWh",
    "H_VAL": "Euro/MWh",
    "H_COST": "Euro",
    "STS_INJECTION": "MWh",
    "STS_WITHDRAWAL": "MWh",
    "STS_LEVEL": "MWh",
    "UNSP_ENRG": "MWh",
    "SPIL_ENRG": "MWh",
    "LOLD": "h",
    "LOLP": "fraction",
    "NPCAP_HOURS": "h",
    "AVL_DTG": "MWh",
    "DTG_MRG": "MWh",
    "NP_COST": "Euro",
    "NODU": "",
    # Links
    "FLOW_LIN": "MWh",
    "UCAP_LIN": "MWh",
    "LOOP_FLOW": "MWh",
    "CONG_FEE_ALG": "Euro",
    "CONG_FEE_ABS": "Euro",
    "MARG_COST": "Euro/MW",
    "CONG_PROB_DIR": "fraction",
    "CONG_PROB_INDIR": "fraction",
    "HURDLE_COST": "Euro",
    # Clusters
    "GENERATION": "MWh",
    "MIN_GEN": "MWh",
    "PROFIT": "Euro",
    "P_INJECTION": "MWh",
    "P_WITHDRAWAL": "MWh",
    "LEVELS": "MWh",
    "CASHFLOW": "Euro",
}
