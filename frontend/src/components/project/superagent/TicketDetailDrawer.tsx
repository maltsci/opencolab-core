import {
  CheckCircleOutlined,
  ClockCircleOutlined,
  CommentOutlined,
  DownloadOutlined,
  NodeIndexOutlined,
  SafetyCertificateOutlined,
  SendOutlined,
} from '@ant-design/icons';
import {
  Alert,
  Button,
  Card,
  Descriptions,
  Drawer,
  Empty,
  Input,
  Space,
  Spin,
  Tabs,
  Tag,
  Typography,
  theme,
} from 'antd';
import { useEffect, useState, type ReactNode } from 'react';
import { useTranslation } from 'react-i18next';

import apiClient from '../../../services/api-client';
import { MarkdownContent } from '../../ui/ChatMessage';
import type { SubmissionSelfCheckResponse } from '../../../types/provenance';
import type { ResearchTicket, TicketDeliverable } from '../../../types/superagent';
import ProvenanceDrawer from '../ProvenanceDrawer';

const { Text, Paragraph } = Typography;

interface TicketDetailDrawerProps {
  projectId: string;
  ticket: ResearchTicket | null;
  submittingId: string | null;
  threadInput: string;
  stageBadgeColors: Record<string, string>;
  stageLabelKeys: Record<string, string>;
  onClose: () => void;
  onThreadInputChange: (val: string) => void;
  onSendThreadMessage: () => void;
  onDiscussInSession: (ticket: ResearchTicket) => void;
  onAnswerAttention: (ticket: ResearchTicket, option: string) => void;
  onExportManuscript: (url: string, filename: string, busyKey: string) => void;
  onRetryExecution: (ticket: ResearchTicket) => void;
  onApproveTicket: (ticket: ResearchTicket, finalize: boolean) => void;
  renderDeliverableTable: (rows: Record<string, unknown>[]) => ReactNode;
  renderMultiAgentArtifacts: (
    deliverable: TicketDeliverable,
    shortKey: string,
  ) => ReactNode;
}

export default function TicketDetailDrawer({
  projectId,
  ticket,
  submittingId,
  threadInput,
  stageBadgeColors,
  stageLabelKeys,
  onClose,
  onThreadInputChange,
  onSendThreadMessage,
  onDiscussInSession,
  onAnswerAttention,
  onExportManuscript,
  onRetryExecution,
  onApproveTicket,
  renderDeliverableTable,
  renderMultiAgentArtifacts,
}: TicketDetailDrawerProps) {
  const { t } = useTranslation();
  const { token } = theme.useToken();
  const [provenanceOpen, setProvenanceOpen] = useState(false);
  const [submissionCheck, setSubmissionCheck] = useState<SubmissionSelfCheckResponse | null>(null);
  const [checkLoading, setCheckLoading] = useState(false);

  const executionLogs = ticket?.execution_log ?? [];

  useEffect(() => {
    if (!ticket || ticket.stage_category !== 'manuscript_writing') {
      setSubmissionCheck(null);
      return;
    }
    let active = true;
    setCheckLoading(true);
    apiClient
      .get<SubmissionSelfCheckResponse>(
        `/projects/${projectId}/tickets/${ticket.id}/submission-check`,
      )
      .then((res) => {
        if (active) setSubmissionCheck(res.data);
      })
      .catch(() => {
        if (active) setSubmissionCheck(null);
      })
      .finally(() => {
        if (active) setCheckLoading(false);
      });
    return () => {
      active = false;
    };
  }, [projectId, ticket]);

  return (
    <>
      <Drawer
        title={ticket ? `${ticket.short_key} — ${ticket.title}` : ''}
        open={!!ticket}
        onClose={onClose}
        size={720}
        extra={
          ticket && (
            <Space size={6}>
              <Button
                size="small"
                icon={<NodeIndexOutlined />}
                onClick={() => setProvenanceOpen(true)}
              >
                {t('provenance.openBtn')}
              </Button>
              <Button
                size="small"
                icon={<CommentOutlined />}
                loading={submittingId === `open-session-${ticket.id}`}
                onClick={() => onDiscussInSession(ticket)}
              >
                {t('superagent.discussInSessionBtn')}
              </Button>
            </Space>
          )
        }
      >
      {ticket && (
        <Space direction="vertical" style={{ width: '100%' }} size={16}>
          <Descriptions size="small" bordered column={2}>
            <Descriptions.Item label={t('superagent.colStage')}>
              <Tag bordered={false} color={stageBadgeColors[ticket.stage] || 'default'}>
                {stageLabelKeys[ticket.stage]
                  ? t(stageLabelKeys[ticket.stage])
                  : ticket.stage}
              </Tag>
            </Descriptions.Item>
            <Descriptions.Item label={t('superagent.colLifecycleStage')}>
              {t(`superagent.stages.${ticket.stage_category}`)}
            </Descriptions.Item>
            <Descriptions.Item label={t('superagent.mandateStrength')}>
              <Tag bordered={false}>
                {t(
                  `superagent.mandateStrengthMap.${String(
                    ticket.mandate?.strength || 'inferred',
                  )}`,
                  { defaultValue: String(ticket.mandate?.strength || 'inferred') },
                )}
              </Tag>
            </Descriptions.Item>
            <Descriptions.Item label={t('superagent.fieldAssignee')}>
              {ticket.assignee_name || '-'}
            </Descriptions.Item>
          </Descriptions>

          {ticket.stage === 'person / answer' && ticket.attention && (
            <Card
              size="small"
              style={{
                background: token.colorWarningBg,
                borderColor: token.colorWarningBorder,
              }}
              title={(
                <Space wrap>
                  <Tag bordered={false} color="gold">{t('superagent.humanInTheLoop')}</Tag>
                  <Text strong style={{ fontSize: 13 }}>
                    {ticket.attention.question}
                  </Text>
                </Space>
              )}
            >
              <Space wrap>
                {(ticket.attention.options || []).map((opt, idx) => (
                  <Button
                    key={opt}
                    type={idx === 0 ? 'primary' : 'default'}
                    icon={idx === 0 ? <CheckCircleOutlined /> : undefined}
                    loading={submittingId === ticket.id}
                    onClick={() => onAnswerAttention(ticket, opt)}
                  >
                    {opt}
                  </Button>
                ))}
              </Space>
            </Card>
          )}

          <Tabs
            defaultActiveKey={ticket.deliverable ? 'deliverable' : 'thread'}
            items={[
              {
                key: 'deliverable',
                label: t('superagent.drawerTabDeliverable'),
                children: ticket.deliverable ? (
                  <Card
                    size="small"
                    title={ticket.deliverable.title}
                    extra={(
                      <Space wrap size={6}>
                        {ticket.stage_category === 'manuscript_writing' && (
                          <>
                            <Button
                              size="small"
                              icon={<DownloadOutlined />}
                              loading={submittingId === `ticket-pdf-${ticket.id}`}
                              onClick={() =>
                                onExportManuscript(
                                  `/projects/${projectId}/tickets/${ticket.id}/export?format=pdf`,
                                  `${ticket.short_key}_manuscript.pdf`,
                                  `ticket-pdf-${ticket.id}`,
                                )
                              }
                            >
                              {t('superagent.downloadPdfBtn')}
                            </Button>
                            <Button
                              size="small"
                              icon={<DownloadOutlined />}
                              loading={submittingId === `ticket-docx-${ticket.id}`}
                              onClick={() =>
                                onExportManuscript(
                                  `/projects/${projectId}/tickets/${ticket.id}/export?format=docx`,
                                  `${ticket.short_key}_manuscript.docx`,
                                  `ticket-docx-${ticket.id}`,
                                )
                              }
                            >
                              {t('superagent.downloadDocxBtn')}
                            </Button>
                          </>
                        )}
                        {ticket.status === 'open' &&
                          [
                            'baseline_reproduction',
                            'innovation_feasibility',
                            'manuscript_writing',
                          ].includes(ticket.stage_category) &&
                          ['blocked', 'failed'].includes(ticket.report_state) && (
                            <Button
                              size="small"
                              loading={submittingId === `retry-baseline-${ticket.id}`}
                              disabled={submittingId !== null}
                              onClick={() => onRetryExecution(ticket)}
                            >
                              {t('common.retry')}
                            </Button>
                          )}
                        {ticket.status === 'open' && ticket.report_state === 'ready' && (
                          <Button
                            size="small"
                            type="primary"
                            icon={<CheckCircleOutlined />}
                            onClick={() => onApproveTicket(ticket, false)}
                          >
                            {t('superagent.approveAndMergeBtn')}
                          </Button>
                        )}
                      </Space>
                    )}
                  >
                    <div style={{ fontSize: 13 }}>
                      <MarkdownContent content={ticket.deliverable.markdown_report} />
                    </div>
                    {ticket.deliverable.metrics_table &&
                      renderDeliverableTable(ticket.deliverable.metrics_table)}
                    {renderMultiAgentArtifacts(ticket.deliverable, ticket.short_key)}
                  </Card>
                ) : (
                  <Empty
                    image={Empty.PRESENTED_IMAGE_SIMPLE}
                    description={t('superagent.noDeliverableYet')}
                  />
                ),
              },
              {
                key: 'thread',
                label: `${t('superagent.drawerTabThread')} (${ticket.thread_messages.length})`,
                children: (
                  <div>
                    <Space
                      direction="vertical"
                      style={{ width: '100%', maxHeight: 420, overflowY: 'auto' }}
                      size={8}
                    >
                      {ticket.thread_messages.length === 0 ? (
                        <Empty
                          image={Empty.PRESENTED_IMAGE_SIMPLE}
                          description={t('superagent.noThreadMessages')}
                        />
                      ) : (
                        ticket.thread_messages.map((msg) => (
                          <div
                            key={msg.id}
                            style={{
                              padding: '8px 12px',
                              borderRadius: token.borderRadius,
                              background:
                                msg.role === 'agent'
                                  ? token.colorPrimaryBg
                                  : token.colorFillQuaternary,
                            }}
                          >
                            <div
                              style={{
                                display: 'flex',
                                justifyContent: 'space-between',
                                marginBottom: 4,
                              }}
                            >
                              <Space size={6}>
                                <Tag
                                  color={msg.role === 'agent' ? 'blue' : 'default'}
                                  style={{ margin: 0 }}
                                >
                                  {msg.author_name}
                                </Tag>
                                {msg.trigger_kind && (
                                  <Text type="secondary" style={{ fontSize: 11 }}>
                                    {msg.trigger_kind}
                                  </Text>
                                )}
                              </Space>
                              <Space size={4}>
                                <ClockCircleOutlined
                                  style={{ fontSize: 11, color: token.colorTextSecondary }}
                                />
                                <Text type="secondary" style={{ fontSize: 11 }}>
                                  {msg.created_at.slice(0, 19).replace('T', ' ')}
                                </Text>
                              </Space>
                            </div>
                            <Paragraph
                              style={{
                                marginBottom: 0,
                                whiteSpace: 'pre-wrap',
                                fontSize: 13,
                              }}
                            >
                              {msg.content}
                            </Paragraph>
                          </div>
                        ))
                      )}
                    </Space>

                    <Space.Compact style={{ width: '100%', marginTop: 12 }}>
                      <Input
                        placeholder={t('superagent.threadInputPlaceholder')}
                        value={threadInput}
                        onChange={(e) => onThreadInputChange(e.target.value)}
                        onPressEnter={onSendThreadMessage}
                      />
                      <Button
                        type="primary"
                        icon={<SendOutlined />}
                        loading={submittingId === 'send-msg'}
                        onClick={onSendThreadMessage}
                      >
                        {t('superagent.sendToAgentBtn')}
                      </Button>
                    </Space.Compact>
                  </div>
                ),
              },
                {
                  key: 'log',
                  label: `${t('superagent.drawerTabLog')} (${executionLogs.length})`,
                  children:
                    executionLogs.length === 0 ? (
                      <Empty
                        image={Empty.PRESENTED_IMAGE_SIMPLE}
                        description={t('superagent.noExecutionLogYet')}
                      />
                    ) : (
                      <Space direction="vertical" style={{ width: '100%' }} size={8}>
                        {executionLogs.map((entry, idx) => {
                          const stepLabel = String(
                            entry.step || entry.node || entry.agent || `Event #${idx + 1}`,
                          );
                          const atLabel = typeof entry.at === 'string' ? entry.at : '';
                          const statusLabel =
                            typeof entry.status === 'string' ? entry.status : '';
                          return (
                            <Card key={`${stepLabel}-${idx}`} size="small">
                              <div
                                style={{
                                  display: 'flex',
                                  justifyContent: 'space-between',
                                  alignItems: 'center',
                                  gap: 8,
                                  flexWrap: 'wrap',
                                }}
                              >
                                <Space size={6}>
                                  <Text strong style={{ fontSize: 12 }}>
                                    {stepLabel}
                                  </Text>
                                  {statusLabel && <Tag style={{ margin: 0 }}>{statusLabel}</Tag>}
                                </Space>
                                {atLabel && (
                                  <Text type="secondary" style={{ fontSize: 11 }}>
                                    {atLabel.slice(0, 19).replace('T', ' ')}
                                  </Text>
                                )}
                              </div>
                              {typeof entry.summary === 'string' && entry.summary && (
                                <Paragraph
                                  type="secondary"
                                  style={{ marginTop: 4, marginBottom: 0, fontSize: 12 }}
                                >
                                  {entry.summary}
                                </Paragraph>
                              )}
                            </Card>
                          );
                        })}
                      </Space>
                    ),
                },
                ...(ticket.stage_category === 'manuscript_writing'
                  ? [
                      {
                        key: 'submission-check',
                        label: (
                          <Space size={4}>
                            <SafetyCertificateOutlined />
                            <span>{t('submissionCheck.tabLabel')}</span>
                          </Space>
                        ),
                        children: checkLoading ? (
                          <div style={{ display: 'flex', justifyContent: 'center', padding: 32 }}>
                            <Spin />
                          </div>
                        ) : !submissionCheck ? (
                          <Empty
                            image={Empty.PRESENTED_IMAGE_SIMPLE}
                            description={t('submissionCheck.unavailable')}
                          />
                        ) : (
                          <Space direction="vertical" style={{ width: '100%' }} size={10}>
                            <Alert
                              showIcon
                              type={submissionCheck.overall_ready ? 'success' : 'warning'}
                              message={
                                submissionCheck.overall_ready
                                  ? t('submissionCheck.readySummary', {
                                      pass: submissionCheck.pass_count,
                                      warning: submissionCheck.warning_count,
                                    })
                                  : t('submissionCheck.needsWorkSummary', {
                                      fail: submissionCheck.fail_count,
                                      warning: submissionCheck.warning_count,
                                    })
                              }
                            />
                            {submissionCheck.items.map((item) => (
                              <Card key={item.key} size="small">
                                <div
                                  style={{
                                    display: 'flex',
                                    justifyContent: 'space-between',
                                    alignItems: 'center',
                                    gap: 8,
                                    marginBottom: 4,
                                  }}
                                >
                                  <Text strong style={{ fontSize: 13 }}>
                                    {item.title}
                                  </Text>
                                  <Tag
                                    color={
                                      item.status === 'pass'
                                        ? 'success'
                                        : item.status === 'warning'
                                          ? 'warning'
                                          : 'error'
                                    }
                                  >
                                    {t(`submissionCheck.status.${item.status}`)}
                                  </Tag>
                                </div>
                                <Paragraph
                                  type="secondary"
                                  style={{ marginBottom: 0, fontSize: 12 }}
                                >
                                  {item.detail}
                                </Paragraph>
                              </Card>
                            ))}
                          </Space>
                        ),
                      },
                    ]
                  : []),
            ]}
          />
        </Space>
      )}
      </Drawer>
      {ticket && (
        <ProvenanceDrawer
          projectId={projectId}
          entityType="ticket"
          entityId={ticket.id}
          open={provenanceOpen}
          onClose={() => setProvenanceOpen(false)}
        />
      )}
    </>
  );
}
