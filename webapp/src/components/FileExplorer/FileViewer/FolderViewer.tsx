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

import ConfirmationDialog from "@/components/dialogs/ConfirmationDialog";
import EmptyView from "@/components/page/EmptyView";
import RouterListItemButton from "@/components/router/RouterListItemButton";
import useConfirm from "@/hooks/useConfirm";
import useEnqueueErrorSnackbar from "@/hooks/useEnqueueErrorSnackbar";
import { toError } from "@/utils/fnUtils";
import DeleteIcon from "@mui/icons-material/Delete";
import FolderDeleteIcon from "@mui/icons-material/FolderDelete";
import MoreVertIcon from "@mui/icons-material/MoreVert";
import {
  Divider,
  IconButton,
  List,
  ListItem,
  ListItemIcon,
  ListItemText,
  ListSubheader,
  Menu,
  MenuItem,
} from "@mui/material";
import { Fragment, useState } from "react";
import { useTranslation } from "react-i18next";
import { getTreeItemIcon, getTreeItemType, isTreeItemFolder, type TreeItemInfo } from "../utils";
import type { ViewerProps } from "./types";
import ViewerHeader from "./ViewerHeader";

function FolderViewer({ item, actions, getItemLinkOptions, onDelete }: ViewerProps) {
  const { t } = useTranslation();
  const deleteAction = useConfirm<TreeItemInfo>();
  const enqueueErrorSnackbar = useEnqueueErrorSnackbar();
  const [menuData, setMenuData] = useState<{ anchorEl: HTMLElement; item: TreeItemInfo } | null>(
    null,
  );

  const childrenData = isTreeItemFolder(item.data)
    ? [...item.data.directories, ...item.data.files]
    : [];

  const children: TreeItemInfo[] = childrenData.map((data) => {
    const name = typeof data === "string" ? data : data.name;

    return {
      type: getTreeItemType(data),
      name,
      path: item.path ? `${item.path}/${name}` : name,
      data,
    };
  });

  ////////////////////////////////////////////////////////////////
  // Event Handlers
  ////////////////////////////////////////////////////////////////

  const handleMenuClose = () => {
    setMenuData(null);
  };

  const handleDeleteClick = async () => {
    handleMenuClose();

    if (!menuData || !onDelete) {
      return;
    }

    const isConfirmed = await deleteAction.showConfirm({ data: menuData.item });

    if (isConfirmed) {
      try {
        await onDelete(menuData.item);
      } catch (err) {
        enqueueErrorSnackbar(t("global.error.delete"), toError(err));
      }
    }
  };

  ////////////////////////////////////////////////////////////////
  // JSX
  ////////////////////////////////////////////////////////////////

  const isDeletingFolder = deleteAction.data?.type === "folder";

  return (
    <>
      <List
        subheader={
          // Use the overlay of the parent `Paper`, so the sticky header matches its background
          <ListSubheader sx={{ backgroundImage: "var(--Paper-overlay)" }}>
            <ViewerHeader name={item.name}>{actions}</ViewerHeader>
          </ListSubheader>
        }
        sx={[
          { overflow: "auto" },
          // Prevent scroll to display
          children.length === 0 && {
            display: "flex",
            flexDirection: "column",
          },
        ]}
        dense
      >
        {children.length > 0 ? (
          children.map((child, index, arr) => {
            const Icon = getTreeItemIcon(child.type);
            const isNotLast = index !== arr.length - 1;

            return (
              <Fragment key={child.name}>
                <ListItem
                  secondaryAction={
                    onDelete && (
                      <IconButton
                        edge="end"
                        aria-label={t("global.delete")}
                        onClick={(event) => {
                          setMenuData({ anchorEl: event.currentTarget, item: child });
                        }}
                      >
                        <MoreVertIcon />
                      </IconButton>
                    )
                  }
                  disablePadding
                >
                  <RouterListItemButton {...getItemLinkOptions(child.path)}>
                    <ListItemIcon>
                      <Icon />
                    </ListItemIcon>
                    <ListItemText
                      title={child.name}
                      primary={child.name}
                      slotProps={{
                        primary: {
                          sx: { overflow: "hidden", textOverflow: "ellipsis" },
                        },
                      }}
                    />
                  </RouterListItemButton>
                </ListItem>
                {isNotLast && <Divider variant="fullWidth" />}
              </Fragment>
            );
          })
        ) : (
          <EmptyView
            title={t("study.fileExplorer.folder.empty")}
            icon={getTreeItemIcon("folder")}
          />
        )}
      </List>
      {onDelete && (
        <>
          {/* Items menu */}
          <Menu anchorEl={menuData?.anchorEl} open={!!menuData} onClose={handleMenuClose}>
            <MenuItem onClick={handleDeleteClick} dense>
              <ListItemIcon>
                <DeleteIcon color="error" />
              </ListItemIcon>
              <ListItemText slotProps={{ primary: { color: "error" } }}>
                {t("global.delete")}
              </ListItemText>
            </MenuItem>
          </Menu>
          {/* Confirm file/folder deletion */}
          <ConfirmationDialog
            title={
              isDeletingFolder
                ? t("study.fileExplorer.folder.deleteConfirm.title")
                : t("study.fileExplorer.file.deleteConfirm.title")
            }
            titleIcon={isDeletingFolder ? FolderDeleteIcon : DeleteIcon}
            confirmButtonText={t("global.delete")}
            cancelButtonText={t("global.cancel")}
            maxWidth="xs"
            open={deleteAction.isPending}
            onConfirm={deleteAction.yes}
            onCancel={deleteAction.no}
          >
            {isDeletingFolder
              ? t("study.fileExplorer.folder.deleteConfirm.message", {
                  folderName: deleteAction.data?.name,
                })
              : t("study.fileExplorer.file.deleteConfirm.message", {
                  fileName: deleteAction.data?.name,
                })}
          </ConfirmationDialog>
        </>
      )}
    </>
  );
}

export default FolderViewer;
