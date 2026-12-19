import {
  ExperimentOutlined,
  PlusOutlined,
  ReloadOutlined,
  TableOutlined,
  WarningOutlined,
} from '@ant-design/icons';
import {
  Button,
  Card,
  Empty,
  Segmented,
  Select,
  Space,
  Table,
  Tag,
  Tooltip,
  Typography,
  message,
} from 'antd';
import { useCallback, useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';

import { useAuth } from '../../../hooks/useAuth';
import apiClient from '../../../services/api-client';
import type { ExperimentRun } from '../../../types/experiment-ledger';
import type { Project } from '../../../types/project';
import ExperimentCompareDrawer from './ExperimentCompareDrawer';
import ExperimentRunDrawer from './ExperimentRunDrawer';
import ExperimentRunModal from './ExperimentRunModal';

const { Text } = Typography;

interface ProjectExperimentsTabProps {
  project: Project;
  canManage: boolean;
  onChanged?: () => void;
}

const STATUS_COLORS: Record<string, string> = {
  completed: 'success',
  failed: 'error',
  running: 'processing',
  planned: 'default',
  invalidated: 'warning',
};

export default function ProjectExperimentsTab({
  project,
  canManage,
  onChanged,
}: ProjectExperimentsTabProps) {
  const { t } = useTranslation();
  const { user } = useAuth();
  const [runs, setRuns] = useState<ExperimentRun[]>([]);
  const [loading, setLoading] = useState(true);
  const [trackFilter, setTrackFilter] = useState<string>('all');
  const [statusFilter, setStatusFilter] = useState<string | undefined>(undefined);
  const [selectedRunIds, setSelectedRunIds] = useState<string[]>([]);
  const [logModalOpen, setLogModalOpen] = useState(false);
  const [activeRun, setActiveRun] = useState<ExperimentRun | null>(null);
  const [compareOpen, setCompareOpen] = useState(false);

  const fetchRuns = useCallback(() => {
    setLoading(true);
    const params: Record<string, string> = {};
    if (trackFilter !== 'all') params.track = trackFilter;
    if (statusFilter) params.status = statusFilter;
    apiClient
      .get<ExperimentRun[]>(`/projects/${project.id}/experiments`, { params })
      .then((res) => setRuns(res.data))
      .catch(() => setRuns([]))
      .finally(() => setLoading(false));
  }, [project.id, statusFilter, trackFilter]);

  useEffect(() => {
    fetchRuns();
  }, [fetchRuns]);

  const handleDelete = async (runId: string) => {
    try {
      await apiClient.delete(`/projects/${project.id}/experiments/${runId}`);
      message.success(t('experiments.deleteSuccess'));
      setActiveRun(null);
      setSelectedRunIds((prev) => prev.filter((id) => id !== runId));
      fetchRuns();
      onChanged?.();
    } catch {
      message.error(t('experiments.deleteFailed'));
    }
  };

  const nextDefaultRound = runs.reduce((max, r) => Math.max(max, r.round_number), 0) || 1;

  return (
    <div>
      <Card
        size="small"
        style={{ marginBottom: 16 }}
        title={(
          <Space size={8}>
            <ExperimentOutlined />
            <Text strong>{t('experiments.ledgerTitle')}</Text>
            <Tag style={{ margin: 0 }}>{runs.length}</Tag>
          </Space>
        )}
        extra={(
          <Space wrap size={8}>
            <Segmented
              size="small"
              value={trackFilter}
              onChange={(val) => setTrackFilter(String(val))}
              options={[
                { value: 'all', label: t('experiments.filterAll') },
                { value: 'computational', label: t('experiments.track.computational') },
                { value: 'wetlab', label: t('experiments.track.wetlab') },
              ]}
            />
            <Select
              size="small"
              allowClear
              style={{ width: 130 }}
              placeholder={t('experiments.fieldStatus')}
              value={statusFilter}
              onChange={setStatusFilter}
              options={[
                { value: 'completed', label: t('experiments.status.completed') },
                { value: 'failed', label: t('experiments.status.failed') },
                { value: 'running', label: t('experiments.status.running') },
                { value: 'planned', label: t('experiments.status.planned') },
              ]}
            />
            <Button
              size="small"
              icon={<TableOutlined />}
              disabled={runs.length === 0}
              onClick={() => setCompareOpen(true)}
            >
              {selectedRunIds.length > 0
                ? t('experiments.compareSelectedBtn', { count: selectedRunIds.length })
                : t('experiments.compareAllBtn')}
            </Button>
            <Button
              size="small"
              type="primary"
              icon={<PlusOutlined />}
              onClick={() => setLogModalOpen(true)}
            >
              {t('experiments.logRunBtn')}
            </Button>
            <Tooltip title={t('common.refresh', 'Refresh')}>
              <Button size="small" icon={<ReloadOutlined />} onClick={fetchRuns} />
            </Tooltip>
          </Space>
        )}
      >
        {!loading && runs.length === 0 ? (
          <Empty
            image={Empty.PRESENTED_IMAGE_SIMPLE}
            description={t('experiments.emptyHint')}
          >
            <Button
              type="primary"
              icon={<PlusOutlined />}
              onClick={() => setLogModalOpen(true)}
            >
              {t('experiments.logRunBtn')}
            </Button>
          </Empty>
        ) : (
          <Table
            size="small"
            loading={loading}
            rowKey="id"
            dataSource={runs}
            scroll={{ x: 'max-content' }}
            pagination={{ pageSize: 10, hideOnSinglePage: true }}
            rowSelection={{
              selectedRowKeys: selectedRunIds,
              onChange: (keys) => setSelectedRunIds(keys.map(String)),
            }}
            onRow={(record) => ({
              onClick: () => setActiveRun(record),
              style: { cursor: 'pointer' },
            })}
            columns={[
              {
                title: t('experiments.colRef'),
                dataIndex: 'short_ref',
                width: 150,
                render: (v: string) => <Text code>{v}</Text>,
              },
              {
                title: t('experiments.fieldRound'),
                dataIndex: 'round_number',
                width: 72,
                render: (v: number) => <Tag bordered={false}>{`R${v}`}</Tag>,
              },
              {
                title: t('experiments.fieldTrack'),
                dataIndex: 'track',
                width: 120,
                render: (v: string) => (
                  <Tag color={v === 'computational' ? 'geekblue' : 'purple'} bordered={false}>
                    {t(`experiments.track.${v}`)}
                  </Tag>
                ),
              },
              {
                title: t('experiments.fieldTitle'),
                dataIndex: 'title',
                render: (v: string) => <Text strong>{v}</Text>,
              },
              {
                title: t('experiments.colPrimaryMetric'),
                render: (_, record) => {
                  const primary = record.metrics[0];
                  if (!primary) return <Text type="secondary">-</Text>;
                  return (
                    <Space size={6} wrap>
                      <Text>
                        {`${primary.metric_name}: ${primary.value ?? '-'}${primary.unit ? ` ${primary.unit}` : ''}`}
                      </Text>
                      {primary.delta_vs_baseline && (
                        <Tag color="blue" bordered={false} style={{ margin: 0, fontSize: 11 }}>
                          {primary.delta_vs_baseline}
                        </Tag>
                      )}
                    </Space>
                  );
                },
              },
              {
                title: t('experiments.colAnomalies'),
                width: 110,
                render: (_, record) =>
                  record.anomalies.length > 0 ? (
                    <Tag
                      icon={<WarningOutlined />}
                      color={record.anomalies.some((a) => a.severity === 'high') ? 'error' : 'warning'}
                    >
                      {record.anomalies.length}
                    </Tag>
                  ) : (
                    <Tag color="success" bordered={false}>
                      {t('experiments.cleanBadge')}
                    </Tag>
                  ),
              },
              {
                title: t('experiments.fieldStatus'),
                dataIndex: 'status',
                width: 100,
                render: (v: string) => (
                  <Tag color={STATUS_COLORS[v] || 'default'}>
                    {t(`experiments.status.${v}`)}
                  </Tag>
                ),
              },
              {
                title: t('experiments.recordedByLabel'),
                dataIndex: 'creator_name',
                width: 120,
                render: (v: string | null) => v || '-',
              },
            ]}
          />
        )}
      </Card>

      <ExperimentRunModal
        projectId={project.id}
        open={logModalOpen}
        defaultRound={nextDefaultRound}
        onCancel={() => setLogModalOpen(false)}
        onCreated={() => {
          setLogModalOpen(false);
          fetchRuns();
          onChanged?.();
        }}
      />

      <ExperimentRunDrawer
        run={activeRun}
        canDelete={
          !!activeRun && (canManage || (!!user && activeRun.created_by === user.id))
        }
        onClose={() => setActiveRun(null)}
        onDelete={(runId) => void handleDelete(runId)}
      />

      <ExperimentCompareDrawer
        projectId={project.id}
        runIds={selectedRunIds}
        open={compareOpen}
        onClose={() => setCompareOpen(false)}
      />
    </div>
  );
}
