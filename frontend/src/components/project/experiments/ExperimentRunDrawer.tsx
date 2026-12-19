import { DeleteOutlined, NodeIndexOutlined, WarningOutlined } from '@ant-design/icons';
import {
  Alert,
  Button,
  Card,
  Descriptions,
  Drawer,
  Empty,
  Popconfirm,
  Space,
  Table,
  Tag,
  Typography,
  theme,
} from 'antd';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';

import type { ExperimentRun } from '../../../types/experiment-ledger';
import ProvenanceDrawer from '../ProvenanceDrawer';

const { Text, Paragraph } = Typography;

interface ExperimentRunDrawerProps {
  run: ExperimentRun | null;
  canDelete: boolean;
  onClose: () => void;
  onDelete: (runId: string) => void;
}

const STATUS_COLORS: Record<string, string> = {
  completed: 'success',
  failed: 'error',
  running: 'processing',
  planned: 'default',
  invalidated: 'warning',
};

export default function ExperimentRunDrawer({
  run,
  canDelete,
  onClose,
  onDelete,
}: ExperimentRunDrawerProps) {
  const { t } = useTranslation();
  const { token } = theme.useToken();
  const [provenanceOpen, setProvenanceOpen] = useState(false);

  const configEntries = run ? Object.entries(run.config || {}) : [];

  return (
    <>
      <Drawer
        title={run ? `${run.short_ref} — ${run.title}` : ''}
        open={!!run}
        onClose={onClose}
        size={680}
        extra={
          run ? (
            <Space size={6}>
              <Button
                size="small"
                icon={<NodeIndexOutlined />}
                onClick={() => setProvenanceOpen(true)}
              >
                {t('provenance.openBtn')}
              </Button>
              {canDelete && (
                <Popconfirm
                  title={t('experiments.deleteConfirm')}
                  onConfirm={() => onDelete(run.id)}
                >
                  <Button size="small" danger icon={<DeleteOutlined />}>
                    {t('common.delete')}
                  </Button>
                </Popconfirm>
              )}
            </Space>
          ) : null
        }
      >
      {run && (
        <Space direction="vertical" style={{ width: '100%' }} size={16}>
          <Descriptions size="small" bordered column={2}>
            <Descriptions.Item label={t('experiments.colRef')}>
              <Text code>{run.short_ref}</Text>
            </Descriptions.Item>
            <Descriptions.Item label={t('experiments.fieldStatus')}>
              <Tag color={STATUS_COLORS[run.status] || 'default'}>
                {t(`experiments.status.${run.status}`)}
              </Tag>
            </Descriptions.Item>
            <Descriptions.Item label={t('experiments.fieldTrack')}>
              <Tag color={run.track === 'computational' ? 'geekblue' : 'purple'}>
                {t(`experiments.track.${run.track}`)}
              </Tag>
            </Descriptions.Item>
            <Descriptions.Item label={t('experiments.fieldRound')}>
              {`Round ${run.round_number}`}
            </Descriptions.Item>
            <Descriptions.Item label={t('experiments.provenanceLabel')}>
              <Tag color={run.provenance?.verified ? 'green' : 'default'}>
                {String(run.provenance?.source_type || 'recorded')}
              </Tag>
            </Descriptions.Item>
            <Descriptions.Item label={t('experiments.recordedByLabel')}>
              {run.creator_name || '-'}
            </Descriptions.Item>
          </Descriptions>

          {run.anomalies.length > 0 && (
            <Card
              size="small"
              title={(
                <Space size={6}>
                  <WarningOutlined style={{ color: token.colorWarning }} />
                  <Text strong>
                    {t('experiments.anomaliesTitle', { count: run.anomalies.length })}
                  </Text>
                </Space>
              )}
            >
              <Space direction="vertical" style={{ width: '100%' }} size={8}>
                {run.anomalies.map((item, idx) => (
                  <Alert
                    key={`${item.code}-${idx}`}
                    showIcon
                    type={
                      item.severity === 'high'
                        ? 'error'
                        : item.severity === 'warning'
                          ? 'warning'
                          : 'info'
                    }
                    message={item.message}
                  />
                ))}
              </Space>
            </Card>
          )}

          {configEntries.length > 0 && (
            <Card size="small" title={t('experiments.configSectionTitle')}>
              <Descriptions size="small" column={1} bordered>
                {configEntries.map(([k, v]) => (
                  <Descriptions.Item key={k} label={k}>
                    <Text code={k.includes('sha') || k.includes('path')}>
                      {typeof v === 'object' ? JSON.stringify(v) : String(v)}
                    </Text>
                  </Descriptions.Item>
                ))}
              </Descriptions>
            </Card>
          )}

          <Card size="small" title={t('experiments.observationsSection')}>
            {run.metrics.length === 0 ? (
              <Empty
                image={Empty.PRESENTED_IMAGE_SIMPLE}
                description={t('experiments.noMetricsRecorded')}
              />
            ) : (
              <Table
                size="small"
                pagination={false}
                scroll={{ x: 'max-content' }}
                rowKey={(_, idx) => String(idx)}
                dataSource={run.metrics}
                columns={[
                  {
                    title: t('experiments.colMetric'),
                    dataIndex: 'metric_name',
                    render: (v: string) => <Text strong>{v}</Text>,
                  },
                  {
                    title: t('experiments.colSample'),
                    dataIndex: 'sample_id',
                    render: (v: string | null) => (v ? <Text code>{v}</Text> : '-'),
                  },
                  {
                    title: t('experiments.colCondition'),
                    dataIndex: 'condition',
                    render: (v: string | null) => v || '-',
                  },
                  {
                    title: t('experiments.colSplit'),
                    dataIndex: 'split',
                    render: (v: string | null) => (v ? <Tag>{v}</Tag> : '-'),
                  },
                  {
                    title: t('experiments.colValue'),
                    dataIndex: 'value',
                    render: (v: unknown, rec) =>
                      v !== null && v !== undefined
                        ? `${v}${rec.unit ? ` ${rec.unit}` : ''}`
                        : '-',
                  },
                  {
                    title: t('experiments.colDelta'),
                    dataIndex: 'delta_vs_baseline',
                    render: (v: string | null) => v || '-',
                  },
                ]}
              />
            )}
          </Card>

          {run.notes && (
            <Card size="small" title={t('experiments.fieldNotes')}>
              <Paragraph style={{ marginBottom: 0, whiteSpace: 'pre-wrap' }}>
                {run.notes}
              </Paragraph>
            </Card>
          )}

          {run.failure_log && (
            <Card size="small" title={t('experiments.fieldFailureLog')}>
              <pre
                style={{
                  margin: 0,
                  padding: 12,
                  borderRadius: token.borderRadius,
                  background: token.colorFillQuaternary,
                  fontSize: 12,
                  overflowX: 'auto',
                  whiteSpace: 'pre-wrap',
                }}
              >
                {run.failure_log}
              </pre>
            </Card>
          )}
        </Space>
      )}
      </Drawer>
      {run && (
        <ProvenanceDrawer
          projectId={run.project_id}
          entityType="experiment_run"
          entityId={run.id}
          open={provenanceOpen}
          onClose={() => setProvenanceOpen(false)}
        />
      )}
    </>
  );
}
