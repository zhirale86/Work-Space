import { Composition, Still } from "remotion";
import { LowerThird } from "./LowerThird";
import { Kpi } from "./Kpi";
import { LogoBug } from "./LogoBug";
import { EndCard } from "./EndCard";
import { NBSP } from "./theme";

const W = 1920;
const H = 1080;
const FPS = 30;

export const RemotionRoot: React.FC = () => (
  <>
    {/* Сцена 1: плашка с именем, 5 с */}
    <Composition
      id="LowerThird"
      component={LowerThird}
      durationInFrames={5 * FPS}
      fps={FPS}
      width={W}
      height={H}
      defaultProps={{ name: "Александр", role: `Направление сервисных решений, Глазово` }}
    />
    {/* Сцена 2: рост ремонтов, 4 с */}
    <Composition
      id="KpiRepairs"
      component={Kpi}
      durationInFrames={4 * FPS}
      fps={FPS}
      width={W}
      height={H}
      defaultProps={{
        value: "×5",
        caption: `Почти в${NBSP}5${NBSP}раз выросло число ремонтов с${NBSP}начала года`,
        arrowUp: true,
      }}
    />
    {/* Сцена 6: отгрузка Prefab, 4 с */}
    <Composition
      id="KpiPrefab"
      component={Kpi}
      durationInFrames={4 * FPS}
      fps={FPS}
      width={W}
      height={H}
      defaultProps={{
        value: `≈1${NBSP}млрд${NBSP}₽`,
        caption: `Отгрузка участка Prefab за${NBSP}год`,
        arrowUp: false,
      }}
    />
    {/* Логотип в углу на весь ролик: прозрачный PNG */}
    <Still id="LogoBug" component={LogoBug} width={W} height={H} />
    {/* Сцена 7: финальная карточка, 5 с */}
    <Composition
      id="EndCard"
      component={EndCard}
      durationInFrames={5 * FPS}
      fps={FPS}
      width={W}
      height={H}
      defaultProps={{
        title: `С${NBSP}наступающим Новым годом!`,
        lead: `Направление сервисных решений, Глазово`,
      }}
    />
  </>
);
