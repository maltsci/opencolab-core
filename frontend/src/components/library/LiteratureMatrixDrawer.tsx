import {
  BulbOutlined,
  CopyOutlined,
  DownloadOutlined,
  FileSearchOutlined,
  ReloadOutlined,
} from '@ant-design/icons';
import {
  Alert,
  Button,
  Card,
  Checkbox,
  Collapse,
  Drawer,
  Empty,
  Popover,
  Space,
  Spin,
  Table,
  Tag,
  Typography,
  message,
  theme,
} from 'antd';
import type { ColumnsType } from 'antd/es/table';
import { useCallback, useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';

import apiClient from '../../services/api-client';
import type {
  LiteratureMatrixResponse,
  LiteratureMatrixRow,
  StructuredField,
} from '../../types/literature-matrix';

const { Text, Paragraph } = Typography;

type MatrixColumnKey =
  | 'problem'
  | 'core_method'
  | 'assumptions'
  | 'datasets'
  | 'baselines'
  | 'key_metrics'
  | 'ablation_findings'
  | 'compute_cost'
  | 'limitations';

const ALL_COLUMN_KEYS: MatrixColumnKey[] = [
  'problem',
  'core_method',
  'assumptions',
  'datasets',
  'baselines',
  'key_metrics',
  'ablation_findings',
  'compute_cost',
  'limitations',
];

const DEFAULT_VISIBLE_COLUMNS: MatrixColumnKey[] = [
  'problem',
  'core_method',
  'datasets',
  'key_metrics',
  'ablation_findings',
  'limitations',
];

interface LiteratureMatrixDrawerProps {
  projectId: string;
  sourceIds?: string[];
  open: boolean;
  onClose: () => void;
}

export default function LiteratureMatrixDrawer({
  projectId,
  sourceIds,
  open,
  onClose,
}: LiteratureMatrixDrawerProps) {
  const { t } = useTranslation();
  const { token } = theme.useToken();
  const [loading, setLoading] = useState(false);
  const [data, setData] = useState<LiteratureMatrixResponse | null>(null);
  const [visibleCols, setVisibleCols] = useState<MatrixColumnKey[]>(DEFAULT_VISIBLE_COLUMNS);

  const loadMatrix = useCallback(() => {
    if (!projectId) return;
    setLoading(true);
    apiClient
      .post<LiteratureMatrixResponse>(`/projects/${projectId}/literature-matrix`, {
        source_ids: sourceIds && sourceIds.length > 0 ? sourceIds : [],
      })
      .then((res) => setData(res.data))
      .catch(() => {
        setData(null);
        message.error(t('literatureMatrix.loadFailed'));
      })
      .finally(() => setLoading(false));
  }, [projectId, sourceIds, t]);

  useEffect(() => {
    if (open) {
      loadMatrix();
    }
  }, [loadMatrix, open]);

  const copyMarkdown = async () => {
    if (!data?.markdown_table) return;
    try {
      await navigator.clipboard.writeText(data.markdown_table);
      message.success(t('literatureMatrix.copiedMarkdown'));
    } catch {
      message.error(t('literatureMatrix.copyFailed'));
    }
  };

  const downloadCsv = () => {
    if (!data?.csv_content) return;
    const blob = new Blob([data.csv_content], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `literature_matrix_${projectId.slice(0, 8)}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const renderFieldCell = (field: StructuredField, row: LiteratureMatrixRow) => {
    if (field.status !== 'extracted' || !field.summary) {
      return (
        <Text type="secondary" style={{ fontSize: 12 }}>
          {t('literatureMatrix.notReported')}
        </Text>
      );
    }

    const popoverContent = (
      <div style={{ maxWidth: 420 }}>
        <Space direction="vertical" size={8} style={{ width: '100%' }}>
          <Text strong style={{ fontSize: 12 }}>
            {t('literatureMatrix.sourceQuotesTitle')}
          </Text>
          {field.quotes.length === 0 ? (
            <Text type="secondary" style={{ fontSize: 12 }}>
              {field.summary}
            </Text>
          ) : (
            field.quotes.map((q, idx) => (
              <div
                key={idx}
                style={{
                  padding: '6px 10px',
                  borderLeft: `3px solid ${token.colorPrimary}`,
                  background: token.colorFillQuaternary,
                  fontSize: 12,
                }}
              >
                {q.section_hint && (
                  <Tag style={{ marginBottom: 4, fontSize: 11 }}>{q.section_hint}</Tag>
                )}
                <Paragraph style={{ marginBottom: 0, fontSize: 12 }}>
                  {`"${q.quote}"`}
                </Paragraph>
              </div>
            ))
          )}
          {row.asset_id && (
            <Typography.Link
              href={`/resources/${encodeURIComponent(row.asset_id)}`}
              target="_blank"
              rel="noreferrer"
              style={{ fontSize: 12 }}
            >
              {t('literatureMatrix.openSourcePreview')}
            </Typography.Link>
          )}
        </Space>
      </div>
    );

    return (
      <Popover content={popoverContent} trigger="click" placement="topLeft">
        <div style={{ cursor: 'pointer' }}>
          <Paragraph
            ellipsis={{ rows: 3 }}
            style={{ marginBottom: 2, fontSize: 12 }}
          >
            {field.summary}
          </Paragraph>
          {field.quotes.length > 0 && (
            <Text type="secondary" style={{ fontSize: 11 }}>
              <FileSearchOutlined /> {t('literatureMatrix.quoteCount', { count: field.quotes.length })}
            </Text>
          )}
        </div>
      </Popover>
    );
  };

  const columns: ColumnsType<LiteratureMatrixRow> = [
    {
      title: t('literatureMatrix.colPaper'),
      dataIndex: 'title',
      fixed: 'left',
      width: 220,
      render: (title: string, row) => (
        <Space direction="vertical" size={2}>
          {row.asset_id ? (
            <Typography.Link
              href={`/resources/${encodeURIComponent(row.asset_id)}`}
              target="_blank"
              rel="noreferrer"
              strong
            >
              {title}
            </Typography.Link>
          ) : (
            <Text strong>{title}</Text>
          )}
          <Space size={4} wrap>
            {row.year && <Tag style={{ margin: 0, fontSize: 11 }}>{row.year}</Tag>}
            {row.tables_count > 0 && (
              <Tag color="blue" bordered={false} style={{ margin: 0, fontSize: 11 }}>
                {t('literatureMatrix.tablesBadge', { count: row.tables_count })}
              </Tag>
            )}
            {row.ablation_tables_count > 0 && (
              <Tag color="purple" bordered={false} style={{ margin: 0, fontSize: 11 }}>
                {t('literatureMatrix.ablationTablesBadge', { count: row.ablation_tables_count })}
              </Tag>
            )}
          </Space>
        </Space>
      ),
    },
    ...visibleCols.map((colKey) => ({
      title: t(`literatureMatrix.col.${colKey}`),
      key: colKey,
      width: 220,
      render: (_: unknown, row: LiteratureMatrixRow) => renderFieldCell(row[colKey], row),
    })),
  ];

  return (
    <Drawer
      title={t('literatureMatrix.drawerTitle')}
      open={open}
      onClose={onClose}
      size={1080}
      extra={(
        <Space wrap size={6}>
          <Button
            size="small"
            icon={<CopyOutlined />}
            disabled={!data || data.row_count === 0}
            onClick={() => void copyMarkdown()}
          >
            {t('literatureMatrix.copyMarkdownBtn')}
          </Button>
          <Button
            size="small"
            icon={<DownloadOutlined />}
            disabled={!data || data.row_count === 0}
            onClick={downloadCsv}
          >
            {t('literatureMatrix.downloadCsvBtn')}
          </Button>
          <Button size="small" icon={<ReloadOutlined />} onClick={loadMatrix} />
        </Space>
      )}
    >
      {loading ? (
        <div style={{ display: 'flex', justifyContent: 'center', padding: 64 }}>
          <Spin />
        </div>
      ) : !data || data.row_count === 0 ? (
        <Empty
          image={Empty.PRESENTED_IMAGE_SIMPLE}
          description={t('literatureMatrix.emptyHint')}
        />
      ) : (
        <Space direction="vertical" style={{ width: '100%' }} size={14}>
          {data.gap_clues.length > 0 && (
            <Collapse
              defaultActiveKey={['gaps']}
              size="small"
              items={[
                {
                  key: 'gaps',
                  label: (
                    <Space size={6}>
                      <BulbOutlined style={{ color: token.colorWarning }} />
                      <Text strong>
                        {t('literatureMatrix.gapCluesTitle', { count: data.gap_clues.length })}
                      </Text>
                    </Space>
                  ),
                  children: (
                    <Space direction="vertical" style={{ width: '100%' }} size={8}>
                      {data.gap_clues.map((clue, idx) => (
                        <Alert
                          key={`${clue.kind}-${idx}`}
                          type={clue.kind === 'dataset_coverage' ? 'warning' : 'info'}
                          showIcon
                          message={clue.summary}
                        />
                      ))}
                    </Space>
                  ),
                },
              ]}
            />
          )}

          <Card size="small" styles={{ body: { padding: '8px 12px' } }}>
            <Space wrap size={8} align="center">
              <Text type="secondary" style={{ fontSize: 12 }}>
                {t('literatureMatrix.columnsToggleLabel')}:
              </Text>
              <Checkbox.Group
                value={visibleCols}
                onChange={(vals) => setVisibleCols(vals as MatrixColumnKey[])}
                options={ALL_COLUMN_KEYS.map((key) => ({
                  value: key,
                  label: t(`literatureMatrix.col.${key}`),
                }))}
              />
            </Space>
          </Card>

          <Table
            size="small"
            rowKey="source_id"
            dataSource={data.rows}
            columns={columns}
            scroll={{ x: 'max-content' }}
            pagination={{ pageSize: 10, hideOnSinglePage: true }}
          />
        </Space>
      )}
    </Drawer>
  );
}
