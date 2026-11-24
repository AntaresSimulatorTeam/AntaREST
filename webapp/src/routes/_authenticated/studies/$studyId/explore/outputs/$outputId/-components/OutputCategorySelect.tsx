/**
 * Copyright (c) 2026, RTE (https://www.rte-france.com)
 *
 * See AUTHORS.txt
 *
 * This Source Code Form is subject to the terms of the Mozilla Public
 * License, v. 2.0. If a copy of the MPL was not distributed with this
 * file, You can obtain one at http://mozilla.org/MPL/2.0/.
 *
 * SPDX-License-Identifier: MPL-2.0
 *
 * This file is part of the Antares project.
 */

import { Autocomplete, TextField } from "@mui/material";
import { useTranslation } from "react-i18next";

interface Props<T extends string> {
  options: T[];
  value: T;
  onChange: (value: T) => void;
  getOptionLabel?: (value: T) => string;
}

function OutputCategorySelect<T extends string>({
  options,
  value,
  onChange,
  getOptionLabel,
}: Props<T>) {
  const { t } = useTranslation();

  ////////////////////////////////////////////////////////////////
  // JSX
  ////////////////////////////////////////////////////////////////

  return (
    <Autocomplete
      disableClearable
      fullWidth
      size="extra-small"
      options={options}
      value={value}
      getOptionLabel={getOptionLabel}
      onChange={(_event, category) => onChange(category)}
      openText={t("global.open")}
      closeText={t("global.close")}
      noOptionsText={t("study.outputs.noCategoriesMatch")}
      slotProps={{
        popper: { sx: { minWidth: "min(320px, 90vw)" } },
        listbox: { sx: { maxHeight: 440 } },
      }}
      renderInput={(params) => (
        <TextField
          {...params}
          size="extra-small"
          label={t("study.outputs.category")}
          slotProps={{ formHelperText: { sx: { mx: 0.5, mt: 0.75, fontSize: 11 } } }}
          helperText={t("study.outputs.categoryHint", { count: options.length })}
        />
      )}
    />
  );
}

export default OutputCategorySelect;
