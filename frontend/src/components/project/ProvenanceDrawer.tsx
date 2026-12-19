import {
  ArrowDownOutlined,
  ArrowUpOutlined,
  LinkOutlined,
  LockOutlined,
  NodeIndexOutlined,
} from '@ant-design/icons';
import { Card, Drawer, Empty, Space, Spin, Tag, Typography, theme } from 'antd';
import { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useNavigate } from 'react-router-dom';

import apiClient from '../../services/api-client';
import type {
  ProvenanceEntityType,
  ProvenanceNode,
  ProvenanceResponse,
} from '../../types/provenance';

const { Text, Paragraph } = Typography;

interface ProvenanceDrawerProps {
  projectId: string;
  entityType: ProvenanceEntityType | null;
  entityId: string | null;
  open: boolean;
  onClose: () => void;
}

const ENTITY_COLORS: Record<ProvenanceEntityType, string> = {
  source: 'blue',
  research_object: 'geekblue',
  experiment_run: 'purple',
  ticket: 'cyan',
};

export default function ProvenanceDrawer({
  projectId,
  entityType,
  entityId,
  open,
  onClose,
}: ProvenanceDrawerProps) {
  const { t } = useTranslation();
  const { token } = theme.useToken();
  const navigate = useNavigate();
  const [loading, setLoading] = useState(false);
  const [data, setData] = useState<ProvenanceResponse | null>(null);

  useEffect(() => {
    if (!open || !entityType || !entityId) return;
    let active = true;
    setLoading(true);
    apiClient
      .get<ProvenanceResponse>(`/projects/${projectId}/provenance/${entityType}/${entityId}`)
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
  }, [entityId, entityType, open, projectId]);

  const renderNodeCard = (node: ProvenanceNode, idx: number) => (
    <Card
      key={`${node.entity_type}-${node.entity_id}-${node.relation}-${idx}`}
      size="small"
      style={{
        background: node.redacted ? token.colorFillQuaternary : token.colorBgContainer,
      }}
    >
      <div
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'flex-start',
          gap: 8,
        }}
      >
        <Space direction="vertical" size={4} style={{ flex: 1, minWidth: 0 }}>
          <Space wrap size={6}>
            <Tag color={ENTITY_COLORS[node.entity_type]} style={{ margin: 0 }}>
              {t(`provenance.entity.${node.entity_type}`)}
            </Tag>
            <Tag bordered={false} style={{ margin: 0, fontSize: 11 }}>
              {node.relation}
            </Tag>
            {node.redacted && (
              <Tag icon={<LockOutlined />} color="warning" style={{ margin: 0 }}>
                {t('provenance.redactedBadge')}
              </Tag>
            )}
          </Space>
          <Text strong style={{ fontSize: 13 }}>
            {node.title}
          </Text>
          {node.subtitle && (
            <Text type="secondary" style={{ fontSize: 12 }}>
              {node.subtitle}
            </Text>
          )}
          {node.quote && (
            <Paragraph
              type="secondary"
              ellipsis={{ rows: 3 }}
              style={{
                marginBottom: 0,
                fontSize: 12,
                paddingLeft: 8,
                borderLeft: `2px solid ${token.colorPrimary}`,
              }}
            >
              {`"${node.quote}"`}
            </Paragraph>
          )}
        </Space>
        {!node.redacted && node.jump_url && (
          <Typography.Link
            onClick={() => {
              onClose();
              navigate(node.jump_url!);
            }}
            style={{ whiteSpace: 'nowrap', fontSize: 12 }}
          >
            <LinkOutlined /> {t('provenance.jumpBtn')}
          </Typography.Link>
        )}
      </div>
    </Card>
  );

  return (
    <Drawer
      title={(
        <Space size={8}>
          <NodeIndexOutlined />
          <span>{t('provenance.drawerTitle')}</span>
        </Space>
      )}
      open={open}
      onClose={onClose}
      size={580}
    >
      {loading ? (
        <div style={{ display: 'flex', justifyContent: 'center', padding: 48 }}>
          <Spin />
        </div>
      ) : !data ? (
        <Empty
          image={Empty.PRESENTED_IMAGE_SIMPLE}
          description={t('provenance.loadFailed')}
        />
      ) : (
        <Space direction="vertical" style={{ width: '100%' }} size={16}>
          <Card size="small" style={{ background: token.colorFillQuaternary }}>
            <Space direction="vertical" size={2}>
              <Tag color={ENTITY_COLORS[data.entity_type]} style={{ width: 'fit-content' }}>
                {t(`provenance.entity.${data.entity_type}`)}
              </Tag>
              <Text strong style={{ fontSize: 14 }}>
                {data.title}
              </Text>
            </Space>
          </Card>

          <Card
            size="small"
            title={(
              <Space size={6}>
                <ArrowUpOutlined />
                <Text strong>{t('provenance.upstreamTitle', { count: data.upstream.length })}</Text>
              </Space>
            )}
          >
            {data.upstream.length === 0 ? (
              <Empty
                image={Empty.PRESENTED_IMAGE_SIMPLE}
                description={t('provenance.noUpstream')}
              />
            ) : (
              <Space direction="vertical" style={{ width: '100%' }} size={8}>
                {data.upstream.map(renderNodeCard)}
              </Space>
            )}
          </Card>

          <Card
            size="small"
            title={(
              <Space size={6}>
                <ArrowDownOutlined />
                <Text strong>{t('provenance.downstreamTitle', { count: data.downstream.length })}</Text>
              </Space>
            )}
          >
            {data.downstream.length === 0 ? (
              <Empty
                image={Empty.PRESENTED_IMAGE_SIMPLE}
                description={t('provenance.noDownstream')}
              />
            ) : (
              <Space direction="vertical" style={{ width: '100%' }} size={8}>
                {data.downstream.map(renderNodeCard)}
              </Space>
            )}
          </Card>
        </Space>
      )}
    </Drawer>
  );
}
