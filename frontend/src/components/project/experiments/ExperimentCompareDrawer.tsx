import { CopyOutlined } from '@ant-design/icons';
import {
  Alert,
  Button,
  Drawer,
  Empty,
  Space,
  Spin,
  Table,
  Tabs,
  Tag,
  Typography,
  message,
  theme,
} from 'antd';
import { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';

import apiClient from '../../../services/api-client';
import type { ExperimentComparisonResponse } from '../../../types/experiment-ledger';

const { Text } = Typography;

interface ExperimentCompareDrawerProps {
  projectId: string;
  runIds: string[];
  open: boolean;
  onClose: () => void;
}

export default function ExperimentCompareDrawer({
  projectId,
  runIds,
  open,
  onClose,
}: ExperimentCompareDrawerProps) {
  const { t } = useTranslation();
  const { token } = theme.useToken();
  const [loading, setLoading] = useState(false);
  const [data, setData] = useState<ExperimentComparisonResponse | null>(null);

  useEffect(() => {
    if (!open) return;
    let active = true;
    setLoading(true);
    const params = runIds.length > 0 ? { run_ids: runIds.join(',') } : undefined;
    apiClient
      .get<ExperimentComparisonResponse>(`/projects/${projectId}/experiments/compare`, { params })
      .then((res) => {
        if (active) setData(res.data);
      })
      .catch(() => {
        if (active) setData(null);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [open, projectId, runIds]);

  const copyText = async (text: string, label: string) => {
    try {
      await navigator.clipboard.writeText(text);
      message.success(t('experiments.copiedFormat', { format: label }));
    } catch {
      message.error(t('experiments.copyFailed'));
    }
  };

  return (
    <Drawer
      title={t('experiments.compareDrawerTitle')}
      open={open}
      onClose={onClose}
      size={780}
    >
      {loading ? (
        <div style={{ display: 'flex', justifyContent: 'center', padding: 48 }}>
          <Spin />
        </div>
      ) : !data || data.rows.length === 0 ? (
        <Empty
          image={Empty.PRESENTED_IMAGE_SIMPLE}
          description={t('experiments.noComparableRuns')}
        />
      ) : (
        <Space direction="vertical" style={{ width: '100%' }} size={14}>
          {data.baseline_ref && (
            <Alert
              type="info"
              showIcon
              message={`${t('experiments.baselineAnchorLabel')}: [${data.baseline_ref.short_ref}] ${data.baseline_ref.title}`}
              description={`${data.baseline_ref.metric_name} = ${data.baseline_ref.value}${data.baseline_ref.unit ? ` ${data.baseline_ref.unit}` : ''}`}
            />
          )}

          <Tabs
            items={[
              {
                key: 'table',
                label: t('experiments.compareTabTable'),
                children: (
                  <Table
                    size="small"
                    pagination={false}
                    scroll={{ x: 'max-content' }}
                    rowKey={(row, idx) => `${row.run_id}-${idx}`}
                    dataSource={data.rows}
                    columns={[
                      {
                        title: t('experiments.provenanceLabel'),
                        dataIndex: 'provenance_tag',
                        render: (v: string) => <Text code>{v}</Text>,
                      },
                      {
                        title: t('experiments.fieldRound'),
                        dataIndex: 'round_number',
                        render: (v: number) => `R${v}`,
                      },
                      {
                        title: t('experiments.fieldTrack'),
                        dataIndex: 'track',
                        render: (v: string) => (
                          <Tag color={v === 'computational' ? 'geekblue' : 'purple'}>
                            {t(`experiments.track.${v}`)}
                          </Tag>
                        ),
                      },
                      {
                        title: t('experiments.colSampleCondition'),
                        render: (_, row) =>
                          [row.sample_id, row.condition].filter(Boolean).join(' / ') || row.title,
                      },
                      {
                        title: t('experiments.colMetric'),
                        dataIndex: 'metric_name',
                      },
                      {
                        title: t('experiments.colValue'),
                        render: (_, row) =>
                          row.value !== null && row.value !== undefined
                            ? `${row.value}${row.unit ? ` ${row.unit}` : ''}`
                            : '-',
                      },
                      {
                        title: t('experiments.colDelta'),
                        dataIndex: 'delta_vs_baseline',
                        render: (v: string | null) => v || '-',
                      },
                    ]}
                  />
                ),
              },
              {
                key: 'markdown',
                label: 'Markdown',
                children: (
                  <Space direction="vertical" style={{ width: '100%' }} size={8}>
                    <Button
                      size="small"
                      icon={<CopyOutlined />}
                      onClick={() => void copyText(data.markdown_table, 'Markdown')}
                    >
                      {t('experiments.copyMarkdownBtn')}
                    </Button>
                    <pre
                      style={{
                        margin: 0,
                        padding: 12,
                        borderRadius: token.borderRadius,
                        background: token.colorFillQuaternary,
                        fontSize: 12,
                        overflowX: 'auto',
                      }}
                    >
                      {data.markdown_table}
                    </pre>
                  </Space>
                ),
              },
              {
                key: 'latex',
                label: 'LaTeX',
                children: (
                  <Space direction="vertical" style={{ width: '100%' }} size={8}>
                    <Button
                      size="small"
                      icon={<CopyOutlined />}
                      onClick={() => void copyText(data.latex_table, 'LaTeX')}
                    >
                      {t('experiments.copyLatexBtn')}
                    </Button>
                    <pre
                      style={{
                        margin: 0,
                        padding: 12,
                        borderRadius: token.borderRadius,
                        background: token.colorFillQuaternary,
                        fontSize: 12,
                        overflowX: 'auto',
                      }}
                    >
                      {data.latex_table}
                    </pre>
                  </Space>
                ),
              },
            ]}
          />
        </Space>
      )}
    </Drawer>
  );
}
