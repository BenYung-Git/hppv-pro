/**
 * Shared layout persist (independent layout_key, same API/UI path).
 * Sport + key keep storage separate; callers share one Bridge.
 */
(function (global) {
  "use strict";

  function layoutUrl(sport, layoutKey) {
    return (
      "/api/layout/" +
      encodeURIComponent(sport) +
      "/" +
      encodeURIComponent(layoutKey)
    );
  }

  async function persistLayout(sport, layoutKey, layout) {
    const resp = await fetch(layoutUrl(sport, layoutKey), {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify({ layout_settings: layout }),
    });
    const data = await resp.json();
    if (!resp.ok || !data || !data.ok) {
      throw new Error((data && data.error) || "save_failed");
    }
    return data;
  }

  async function fetchLayout(sport, layoutKey) {
    const resp = await fetch(layoutUrl(sport, layoutKey), {
      headers: { Accept: "application/json" },
    });
    const data = await resp.json();
    if (!resp.ok || !data || !data.ok) {
      throw new Error((data && data.error) || "load_failed");
    }
    return data;
  }

  /**
   * Apply persist/load payload onto a mutable state bag:
   *   { layoutSaved, layoutDraft, catalog, rebuildSortable?, layoutEditor? }
   */
  function applyLayoutPayload(state, data) {
    if (!state || !data) return state;
    if (data.layout_settings) {
      state.layoutSaved = data.layout_settings;
      state.layoutDraft = JSON.parse(JSON.stringify(data.layout_settings));
    }
    if (Array.isArray(data.catalog)) {
      state.catalog = data.catalog;
      if (typeof state.rebuildSortable === "function") state.rebuildSortable();
    }
    if (state.layoutEditor && typeof state.layoutEditor.replaceSettings === "function") {
      state.layoutEditor.replaceSettings(state.layoutSaved);
    }
    return state;
  }

  /**
   * Build standard HppvLayoutEditor messages from a MSG bag
   * (layoutSortEmpty / layoutSortAsc / … naming used by racing pages).
   */
  function editorMessagesFromMsg(MSG) {
    MSG = MSG || {};
    return {
      sortEmpty: MSG.layoutSortEmpty,
      sortAsc: MSG.layoutSortAsc,
      sortDesc: MSG.layoutSortDesc,
      sortUnsupported: MSG.sortUnsupported,
      moveUp: MSG.layoutMoveUp,
      moveDown: MSG.layoutMoveDown,
      widthInvalid: MSG.layoutWidthInvalid,
      saveOk: MSG.layoutSaved,
      saveFail: MSG.layoutSaveFailed,
    };
  }

  async function persistTypography(settings) {
    const resp = await fetch("/api/ui/list-typography", {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify({ list_typography: settings }),
    });
    const data = await resp.json();
    if (!resp.ok || !data || !data.ok || !data.list_typography) {
      throw new Error((data && data.error) || "typography_save_failed");
    }
    return data.list_typography;
  }

  function applyListTypographyCss(settings) {
    if (!settings) return;
    const root = document.documentElement;
    if (settings.list_font_family) {
      root.style.setProperty(
        "--hppv-list-font-family",
        String(settings.list_font_family)
      );
    }
    if (settings.list_font_size) {
      root.style.setProperty("--hppv-list-font-size", String(settings.list_font_size));
    }
  }

  /** Shared typography fields for HppvLayoutEditor.create cfg. */
  function typographyEditorFields(opts) {
    opts = opts || {};
    const Bridge = global.HppvRacingLayoutBridge;
    return {
      initialTypography: opts.initialTypography,
      saveTypography: function (draft) {
        return Bridge.persistTypography(draft);
      },
      applyListTypographyCss: Bridge.applyListTypographyCss,
    };
  }

  global.HppvRacingLayoutBridge = {
    layoutUrl: layoutUrl,
    persistLayout: persistLayout,
    fetchLayout: fetchLayout,
    applyLayoutPayload: applyLayoutPayload,
    editorMessagesFromMsg: editorMessagesFromMsg,
    persistTypography: persistTypography,
    applyListTypographyCss: applyListTypographyCss,
    typographyEditorFields: typographyEditorFields,
  };
})(window);
