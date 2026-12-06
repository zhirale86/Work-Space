import React from "react";
import { Scene } from "../timeline";
import { HookPhone } from "./HookPhone";

/**
 * Реестр сцен: id сцены из script.json → компонент.
 * Сцена без записи рисуется DefaultScene (карточки фраз).
 * Для нового ролика: создай файл сцены, добавь сюда, удали примеры.
 */
export const SCENES: Record<string, React.FC<{ scene: Scene }>> = {
  hook: HookPhone,
};
