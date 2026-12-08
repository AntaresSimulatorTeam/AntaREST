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

import { outputQueries } from "@/queries/outputs/queries";
import { taskQueries } from "@/queries/tasks/queries";
import type { GemsViewsState } from "@/services/api/studies/outputs/gemsViews/types";
import type { OutputParams } from "@/services/api/studies/outputs/types";
import type { Task } from "@/services/api/tasks/types";
import { isTaskFinished } from "@/services/api/tasks/utils";
import { useQueries, useQueryClient } from "@tanstack/react-query";
import { isAxiosError } from "axios";
import { useEffect, useState } from "react";

interface ObservedTask {
  id: Task["id"];
  finishedTask?: Task;
}

interface Params extends OutputParams {
  metadata: GemsViewsState | undefined;
  active: boolean;
}

function useGemsViewsMaterializationTask({ studyId, outputId, metadata, active }: Params) {
  const client = useQueryClient();
  const [observedTask, setObservedTask] = useState<ObservedTask>();
  const taskId = observedTask?.id;
  const queries =
    active && taskId && !observedTask.finishedTask ? [taskQueries.monitor(taskId)] : [];
  const task = useQueries({ queries }).at(0);
  const finishedTask = task?.data && isTaskFinished(task.data) ? task.data : undefined;
  const taskMissing = isAxiosError(task?.error) && task.error.response?.status === 404;

  // A metadata refresh can report NOT_FOUND before the last task poll reports its outcome.
  if (metadata?.status === "IN_PROGRESS" && observedTask?.id !== metadata.taskId) {
    setObservedTask({ id: metadata.taskId });
  } else if (
    observedTask &&
    (metadata?.status === "READY" || (metadata?.status === "NOT_FOUND" && taskMissing))
  ) {
    // After task retention expires, both endpoints can report that there is nothing to resume.
    setObservedTask(undefined);
  }

  useEffect(() => {
    if (taskId === undefined || (!finishedTask && !taskMissing)) {
      return;
    }

    const { queryKey } = outputQueries.gemsViews({ studyId, outputId });
    const views = client.getQueryData(queryKey);

    // Even a failed task can race another preparation that successfully produced metadata.
    if (
      views?.status === "NOT_FOUND" ||
      (views?.status === "IN_PROGRESS" && views.taskId === taskId)
    ) {
      if (finishedTask) {
        setObservedTask({ id: taskId, finishedTask });
      }

      void client.invalidateQueries({ queryKey, exact: true });
    }
  }, [client, studyId, outputId, taskId, finishedTask, taskMissing]);

  return { task, lastFinishedTask: observedTask?.finishedTask };
}

export default useGemsViewsMaterializationTask;
