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

import SimpleLoader from "@/components/loaders/SimpleLoader";
import EmptyView from "@/components/page/EmptyView";
import ErrorView from "@/components/page/ErrorView";
import RefetchErrorAlert from "@/components/queries/RefetchErrorAlert";
import { flexContentSx } from "@/components/styles";
import { outputMutations } from "@/queries/outputs/mutations";
import { outputQueries } from "@/queries/outputs/queries";
import type { OutputParams } from "@/services/api/studies/outputs/types";
import { TaskStatus } from "@/services/api/tasks/constants";
import { getErrorMessage } from "@/utils/apiUtils";
import GridOffIcon from "@mui/icons-material/GridOff";
import { Box, Button, Stack } from "@mui/material";
import { useMutation, useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { workspaceStyles } from "../../styles";
import GemsResults from "../GemsResults";
import useGemsViewsMaterializationTask from "./useGemsViewsMaterializationTask";

interface Props extends OutputParams {
  nbYears: number;
  active: boolean;
}

function GemsViews({ studyId, outputId, nbYears, active }: Props) {
  const { t } = useTranslation();
  const metadata = useQuery({
    ...outputQueries.gemsViews({ studyId, outputId }),
    enabled: active,
    subscribed: active,
  });
  const preparation = useMutation(outputMutations.materializeGemsViews({ studyId, outputId }));
  const { task, lastFinishedTask } = useGemsViewsMaterializationTask({
    studyId,
    outputId,
    metadata: metadata.data,
    active,
  });

  ////////////////////////////////////////////////////////////////
  // Event Handlers
  ////////////////////////////////////////////////////////////////

  function handleRefresh() {
    void metadata.refetch();

    if (task?.isError) {
      void task.refetch();
    }
  }

  ////////////////////////////////////////////////////////////////
  // JSX
  ////////////////////////////////////////////////////////////////

  if (!active) {
    return null;
  }

  if (metadata.data?.status === "READY") {
    return (
      <Stack direction="column" sx={workspaceStyles.view}>
        <RefetchErrorAlert
          isRefetchError={metadata.isRefetchError}
          error={metadata.error}
          action={
            <Button color="inherit" disabled={metadata.isFetching} onClick={handleRefresh}>
              {t("global.retry")}
            </Button>
          }
        />
        <Box sx={flexContentSx}>
          <GemsResults
            studyId={studyId}
            outputId={outputId}
            nbYears={nbYears}
            views={metadata.data.views}
          />
        </Box>
      </Stack>
    );
  }

  const loadError = metadata.error ?? task?.error;

  if (loadError) {
    return (
      <ErrorView
        error={getErrorMessage(loadError)}
        primaryActions={<Button onClick={handleRefresh}>{t("global.retry")}</Button>}
      />
    );
  }

  if (!metadata.data) {
    return <SimpleLoader message="global.loading" />;
  }

  if (metadata.data.status === "IN_PROGRESS" || task || preparation.isPending) {
    return <SimpleLoader message="study.outputs.gems.preparing" />;
  }

  const failed =
    lastFinishedTask?.status === TaskStatus.Failed ||
    lastFinishedTask?.status === TaskStatus.Timeout;
  const cancelled = lastFinishedTask?.status === TaskStatus.Cancelled;
  const canRetry = preparation.isError || failed || cancelled;
  const action = (
    <Button variant="contained" onClick={() => preparation.mutate()}>
      {t(canRetry ? "global.retry" : "study.outputs.gems.prepare")}
    </Button>
  );

  if (canRetry) {
    return (
      <ErrorView
        error={
          (preparation.error && getErrorMessage(preparation.error)) ||
          (failed && lastFinishedTask?.result?.message) ||
          t(
            cancelled
              ? "study.outputs.gems.preparationCancelled"
              : "study.outputs.gems.preparationFailed",
          )
        }
        primaryActions={action}
      />
    );
  }

  return (
    <EmptyView
      title={t("study.outputs.gems.preparationRequired")}
      icon={GridOffIcon}
      primaryActions={action}
    />
  );
}

export default GemsViews;
