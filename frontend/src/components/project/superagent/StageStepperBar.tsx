import {
  MoreOutlined,
  PlusOutlined,
  ReloadOutlined,
  RocketOutlined,
  SettingOutlined,
  SyncOutlined,
} from '@ant-design/icons';
import { Badge, Button, Card, Dropdown, Space, Tag, Tooltip, Typography, theme } from 'antd';
import { useTranslation } from 'react-i18next';

import type {
  AcceptMode,
  PipelineStageSummary,
  StageCategory,
} from '../../../types/superagent';

const { Text } = Typography;

export const STAGE_ORDER: StageCategory[] = [
  'problem_framing',
  'baseline_reproduction',
  'innovation_feasibility',
  'experiment_iteration',
  'manuscript_writing',
];

interface StageStepperBarProps {
  pipelineStages: PipelineStageSummary[];
  selectedStage: StageCategory | null;
  acceptMode: AcceptMode;
  activeWorkers: number;
  scanLoading: boolean;
  onSelectStage: (stage: StageCategory) => void;
  onAddQuestion: () => void;
  onScanLiterature: () => void;
  onNewTicket: () => void;
  onOpenPolicy: () => void;
  onRefresh: () => void;
}

export default function StageStepperBar({
  pipelineStages,
  selectedStage,
  acceptMode,
  activeWorkers,
  scanLoading,
  onSelectStage,
  onAddQuestion,
  onScanLiterature,
  onNewTicket,
  onOpenPolicy,
  onRefresh,
}: StageStepperBarProps) {
  const { t } = useTranslation();
  const { token } = theme.useToken();

  const stageMap = new Map<StageCategory, PipelineStageSummary>();
  pipelineStages.forEach((s) => stageMap.set(s.stage_category, s));

  const modeLabel =
    acceptMode === 'auto'
      ? t('superagent.modeAuto')
      : acceptMode === 'observe'
        ? t('superagent.modeObserve')
        : t('superagent.modeOff');

  return (
    <Card
      size="small"
      style={{ marginBottom: 16, borderColor: token.colorBorderSecondary }}
      title={(
        <Space size={8}>
          <RocketOutlined style={{ color: token.colorPrimary }} />
          <Text strong>{t('superagent.pipelineTitle')}</Text>
        </Space>
      )}
      extra={(
        <Space wrap size={6}>
          <Button
            size="small"
            type="primary"
            icon={<PlusOutlined />}
            onClick={onAddQuestion}
          >
            {t('superagent.defineQuestionBtn')}
          </Button>
          <Button
            size="small"
            icon={<SyncOutlined />}
            loading={scanLoading}
            onClick={onScanLiterature}
          >
            {t('superagent.scanLiteratureBtn')}
          </Button>
          <Dropdown
            menu={{
              items: [
                {
                  key: 'new-ticket',
                  icon: <PlusOutlined />,
                  label: t('superagent.newTicketBtn'),
                  onClick: onNewTicket,
                },
                {
                  key: 'policy',
                  icon: <SettingOutlined />,
                  label: `${t('superagent.automationBtn')} (${modeLabel})`,
                  onClick: onOpenPolicy,
                },
              ],
            }}
            trigger={['click']}
          >
            <Button size="small" icon={<MoreOutlined />}>
              {t('superagent.moreActionsBtn')}
            </Button>
          </Dropdown>
          <Tooltip title={`${t('superagent.automationBtn')} (${modeLabel})`}>
            <Badge dot={activeWorkers > 0} offset={[-2, 2]}>
              <Button
                size="small"
                icon={<SettingOutlined />}
                aria-label={t('superagent.automationBtn')}
                onClick={onOpenPolicy}
              />
            </Badge>
          </Tooltip>
          <Tooltip title={t('common.refresh', 'Refresh')}>
            <Button
              size="small"
              icon={<ReloadOutlined />}
              aria-label={t('common.refresh', 'Refresh')}
              onClick={onRefresh}
            />
          </Tooltip>
        </Space>
      )}
    >
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(170px, 1fr))',
          gap: 10,
        }}
      >
        {STAGE_ORDER.map((stageKey, index) => {
          const st = stageMap.get(stageKey);
          const isSelected = selectedStage === stageKey;
          const status = st?.status || 'empty';
          const borderColor = isSelected
            ? token.colorPrimary
            : status === 'needs_person'
              ? token.colorWarning
              : status === 'completed'
                ? token.colorSuccess
                : token.colorBorderSecondary;

          return (
            <div
              key={stageKey}
              role="button"
              tabIndex={0}
              onClick={() => onSelectStage(stageKey)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                  e.preventDefault();
                  onSelectStage(stageKey);
                }
              }}
              style={{
                padding: '10px 12px',
                borderRadius: token.borderRadius,
                border: `1.5px solid ${borderColor}`,
                background: isSelected ? token.colorPrimaryBg : token.colorBgContainer,
                cursor: 'pointer',
                transition: 'border-color 0.15s, background-color 0.15s',
              }}
            >
              <div
                style={{
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                  marginBottom: 4,
                }}
              >
                <Text type="secondary" style={{ fontSize: 11 }}>
                  {`${t('superagent.stagePrefix')} ${index + 1}`}
                </Text>
                {status === 'completed' && (
                  <Tag color="success" style={{ margin: 0, fontSize: 11 }}>
                    {t('superagent.statusCompleted')}
                  </Tag>
                )}
                {status === 'needs_person' && (
                  <Tag color="warning" style={{ margin: 0, fontSize: 11 }}>
                    {t('superagent.statusNeedsYou')}
                  </Tag>
                )}
                {status === 'active' && (
                  <Tag color="processing" style={{ margin: 0, fontSize: 11 }}>
                    {t('superagent.statusWorking')}
                  </Tag>
                )}
                {status === 'empty' && (
                  <Tag style={{ margin: 0, fontSize: 11 }}>
                    {t('superagent.statusPending')}
                  </Tag>
                )}
              </div>
              <Text strong style={{ display: 'block', fontSize: 13 }}>
                {t(`superagent.stages.${stageKey}`)}
              </Text>
              <div style={{ marginTop: 6, display: 'flex', alignItems: 'center', gap: 6, flexWrap: 'wrap' }}>
                <Text type="secondary" style={{ fontSize: 12 }}>
                  {t('superagent.precipitatedCount', {
                    count: st?.accepted_count ?? 0,
                  })}
                </Text>
                {st?.person_ticket_count ? (
                  <Tag color="gold" bordered={false} style={{ margin: 0, fontSize: 11 }}>
                    {st.person_ticket_count}
                  </Tag>
                ) : null}
                {st?.latest_round ? (
                  <Tag color="purple" bordered={false} style={{ margin: 0, fontSize: 11 }}>
                    {`R${st.latest_round}`}
                  </Tag>
                ) : null}
              </div>
            </div>
          );
        })}
      </div>
    </Card>
  );
}
