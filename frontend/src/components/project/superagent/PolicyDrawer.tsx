import { Card, Drawer, Radio, Select, Space, Switch, Tag, Typography, theme } from 'antd';
import { useTranslation } from 'react-i18next';

import type { AcceptMode, SuperagentOverview } from '../../../types/superagent';

const { Text, Paragraph } = Typography;

interface PolicyDrawerProps {
  open: boolean;
  canManage: boolean;
  overview: SuperagentOverview;
  onClose: () => void;
  onModeChange: (mode: AcceptMode) => void;
  onDomainPluginChange: (pluginChoice: 'universal' | 'amp-design-pack') => void;
  onToggleRule: (ruleId: string, isEnabled: boolean) => void;
}

export default function PolicyDrawer({
  open,
  canManage,
  overview,
  onClose,
  onModeChange,
  onDomainPluginChange,
  onToggleRule,
}: PolicyDrawerProps) {
  const { t } = useTranslation();
  const { token } = theme.useToken();
  const { executor, flow_24h, policy } = overview;

  return (
    <Drawer
      title={t('superagent.policyModalTitle', { version: policy.version })}
      placement="right"
      size={540}
      open={open}
      onClose={onClose}
    >
      <Space direction="vertical" style={{ width: '100%' }} size={16}>
        {/* Accept Mode & Executor Status */}
        <Card size="small" title={t('superagent.executorSectionTitle')}>
          <Space direction="vertical" style={{ width: '100%' }} size={12}>
            <div
              style={{
                display: 'flex',
                justifyContent: 'space-between',
                alignItems: 'center',
                flexWrap: 'wrap',
                gap: 8,
              }}
            >
              <Text type="secondary" style={{ fontSize: 12 }}>
                {t('superagent.policyModeLabel')}
              </Text>
              <Radio.Group
                size="small"
                value={policy.accept_mode}
                disabled={!canManage}
                onChange={(e) => onModeChange(e.target.value)}
                optionType="button"
                buttonStyle="solid"
                options={[
                  { label: t('superagent.modeAuto'), value: 'auto' },
                  { label: t('superagent.modeObserve'), value: 'observe' },
                  { label: t('superagent.modeOff'), value: 'off' },
                ]}
              />
            </div>

            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, alignItems: 'center' }}>
              <Text type="secondary" style={{ fontSize: 12 }}>
                {t('superagent.executorLabel')}:
              </Text>
              <Tag color="processing" style={{ margin: 0 }}>
                {`${executor.running} / ${executor.max_workers} ${t('superagent.running')}`}
              </Tag>
              <Tag style={{ margin: 0 }}>{`${executor.queued} ${t('superagent.queued')}`}</Tag>
              {executor.idle > 0 && (
                <Tag color="purple" style={{ margin: 0 }}>
                  {`${executor.idle} ${t('superagent.waitingWetlab')}`}
                </Tag>
              )}
            </div>

            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, alignItems: 'center' }}>
              <Text type="secondary" style={{ fontSize: 12 }}>
                {t('superagent.flow24hLabel')}:
              </Text>
              <Text style={{ fontSize: 12 }}>
                {t('superagent.flowStats', {
                  received: flow_24h.received,
                  accepted: flow_24h.accepted,
                  completed: flow_24h.completed,
                })}
              </Text>
            </div>
          </Space>
        </Card>

        {/* Domain Plugin Adapter */}
        <Card size="small" style={{ background: token.colorFillQuaternary }}>
          <Space direction="vertical" style={{ width: '100%' }} size={8}>
            <div>
              <Text strong>{t('superagent.domainPluginAdapterTitle')}</Text>
              <Paragraph
                type="secondary"
                style={{ marginTop: 4, marginBottom: 0, fontSize: 12 }}
              >
                {t('superagent.domainPluginAdapterDesc')}
              </Paragraph>
            </div>
            <Select
              style={{ width: '100%' }}
              disabled={!canManage}
              value={
                policy.enabled_plugins?.includes('amp-design-pack')
                  ? 'amp-design-pack'
                  : 'universal'
              }
              onChange={onDomainPluginChange}
              options={[
                {
                  value: 'universal',
                  label: t('superagent.domainPluginUniversal'),
                },
                {
                  value: 'amp-design-pack',
                  label: t('superagent.domainPluginAmp'),
                },
              ]}
            />
          </Space>
        </Card>

        {/* Proactive Rules */}
        <div>
          <Paragraph type="secondary" style={{ marginBottom: 10, fontSize: 12 }}>
            {t('superagent.policyModalDesc')}
          </Paragraph>
          <Space direction="vertical" style={{ width: '100%' }} size={10}>
            {policy.rules.map((rule) => (
              <Card key={rule.id} size="small">
                <div
                  style={{
                    display: 'flex',
                    justifyContent: 'space-between',
                    alignItems: 'flex-start',
                    gap: 12,
                  }}
                >
                  <div>
                    <Space wrap size={6}>
                      <Text strong>{rule.name}</Text>
                      <Tag>{t(`superagent.stages.${rule.stage_category}`)}</Tag>
                    </Space>
                    <Paragraph
                      type="secondary"
                      style={{ marginTop: 4, marginBottom: 6, fontSize: 12 }}
                    >
                      {rule.description}
                    </Paragraph>
                    <Space size={4} wrap>
                      {rule.trigger_events.map((ev) => (
                        <Tag key={ev} color="cyan" style={{ fontSize: 11 }}>
                          {ev}
                        </Tag>
                      ))}
                    </Space>
                  </div>
                  <Switch
                    checked={rule.is_enabled}
                    disabled={!canManage}
                    onChange={(checked) => onToggleRule(rule.id, checked)}
                  />
                </div>
              </Card>
            ))}
          </Space>
        </div>
      </Space>
    </Drawer>
  );
}
