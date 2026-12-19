import { MinusCircleOutlined, PlusOutlined } from '@ant-design/icons';
import {
  Button,
  Divider,
  Form,
  Input,
  InputNumber,
  Modal,
  Radio,
  Segmented,
  Select,
  Space,
  message,
} from 'antd';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';

import apiClient from '../../../services/api-client';
import type { ExperimentStatus, ExperimentTrack } from '../../../types/experiment-ledger';

interface ExperimentRunModalProps {
  projectId: string;
  open: boolean;
  defaultRound?: number;
  onCancel: () => void;
  onCreated: () => void;
}

interface MetricFormItem {
  metric_name?: string;
  sample_id?: string;
  condition?: string;
  value?: string;
  unit?: string;
  split?: string;
}

interface RunFormValues {
  title: string;
  track: ExperimentTrack;
  status: ExperimentStatus;
  round_number: number;
  repo_ref?: string;
  commit_sha?: string;
  script_path?: string;
  dataset_version?: string;
  hyperparameters?: string;
  protocol_version?: string;
  batch_id?: string;
  reagents?: string;
  equipment?: string;
  metrics?: MetricFormItem[];
  csv_content?: string;
  notes?: string;
  failure_log?: string;
}

export default function ExperimentRunModal({
  projectId,
  open,
  defaultRound = 1,
  onCancel,
  onCreated,
}: ExperimentRunModalProps) {
  const { t } = useTranslation();
  const [form] = Form.useForm<RunFormValues>();
  const [submitting, setSubmitting] = useState(false);
  const [inputMode, setInputMode] = useState<'form' | 'csv'>('form');

  const track = Form.useWatch('track', form) || 'computational';
  const status = Form.useWatch('status', form) || 'completed';

  const handleFinish = async (values: RunFormValues) => {
    setSubmitting(true);
    try {
      const config: Record<string, unknown> =
        values.track === 'computational'
          ? {
              ...(values.repo_ref ? { repo_ref: values.repo_ref.trim() } : {}),
              ...(values.commit_sha ? { commit_sha: values.commit_sha.trim() } : {}),
              ...(values.script_path ? { script_path: values.script_path.trim() } : {}),
              ...(values.dataset_version ? { dataset_version: values.dataset_version.trim() } : {}),
              ...(values.hyperparameters ? { hyperparameters: values.hyperparameters.trim() } : {}),
            }
          : {
              ...(values.protocol_version ? { protocol_version: values.protocol_version.trim() } : {}),
              ...(values.batch_id ? { batch_id: values.batch_id.trim() } : {}),
              ...(values.reagents ? { reagents: values.reagents.trim() } : {}),
              ...(values.equipment ? { equipment: values.equipment.trim() } : {}),
            };

      const parsedMetrics =
        inputMode === 'form'
          ? (values.metrics || [])
              .filter((m) => m && (m.metric_name || m.value || m.sample_id))
              .map((m) => {
                const rawVal = m.value?.trim();
                const num = rawVal !== undefined && rawVal !== '' && !Number.isNaN(Number(rawVal))
                  ? Number(rawVal)
                  : rawVal || null;
                return {
                  metric_name: m.metric_name?.trim() || 'primary_metric',
                  sample_id: m.sample_id?.trim() || null,
                  condition: m.condition?.trim() || null,
                  value: num,
                  unit: m.unit?.trim() || null,
                  split: m.split?.trim() || null,
                };
              })
          : [];

      await apiClient.post(`/projects/${projectId}/experiments`, {
        title: values.title,
        track: values.track,
        status: values.status,
        round_number: values.round_number || 1,
        config,
        metrics: parsedMetrics,
        csv_content: inputMode === 'csv' ? values.csv_content || null : null,
        notes: values.notes || null,
        failure_log: values.failure_log || null,
      });

      message.success(t('experiments.createSuccess'));
      form.resetFields();
      setInputMode('form');
      onCreated();
    } catch (err: unknown) {
      const detail = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
      message.error(detail || t('experiments.createFailed'));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Modal
      title={t('experiments.logRunModalTitle')}
      open={open}
      onCancel={onCancel}
      onOk={() => form.submit()}
      confirmLoading={submitting}
      width={720}
      destroyOnHidden
    >
      <Form
        form={form}
        layout="vertical"
        initialValues={{
          track: 'computational',
          status: 'completed',
          round_number: defaultRound,
          metrics: [{ metric_name: '', value: '', unit: '', split: '' }],
        }}
        onFinish={handleFinish}
      >
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 140px 150px', gap: 12 }}>
          <Form.Item
            name="title"
            label={t('experiments.fieldTitle')}
            rules={[{ required: true }]}
          >
            <Input placeholder={t('experiments.fieldTitlePlaceholder')} />
          </Form.Item>
          <Form.Item name="round_number" label={t('experiments.fieldRound')}>
            <InputNumber min={1} max={999} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="status" label={t('experiments.fieldStatus')}>
            <Select
              options={[
                { value: 'completed', label: t('experiments.status.completed') },
                { value: 'failed', label: t('experiments.status.failed') },
                { value: 'running', label: t('experiments.status.running') },
                { value: 'planned', label: t('experiments.status.planned') },
              ]}
            />
          </Form.Item>
        </div>

        <Form.Item name="track" label={t('experiments.fieldTrack')}>
          <Radio.Group
            optionType="button"
            buttonStyle="solid"
            options={[
              { value: 'computational', label: t('experiments.track.computational') },
              { value: 'wetlab', label: t('experiments.track.wetlab') },
            ]}
          />
        </Form.Item>

        {track === 'computational' ? (
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
            <Form.Item name="script_path" label={t('experiments.fieldScriptPath')}>
              <Input placeholder="scripts/train_model.py" />
            </Form.Item>
            <Form.Item name="commit_sha" label={t('experiments.fieldCommitSha')}>
              <Input placeholder="e.g. a1b2c3d" />
            </Form.Item>
            <Form.Item name="dataset_version" label={t('experiments.fieldDatasetVersion')}>
              <Input placeholder="e.g. dataset-v2.1" />
            </Form.Item>
            <Form.Item name="hyperparameters" label={t('experiments.fieldHyperparameters')}>
              <Input placeholder="lr=1e-4, batch_size=32, seed=42" />
            </Form.Item>
          </div>
        ) : (
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
            <Form.Item name="protocol_version" label={t('experiments.fieldProtocolVersion')}>
              <Input placeholder="e.g. SOP-v1.2" />
            </Form.Item>
            <Form.Item name="batch_id" label={t('experiments.fieldBatchId')}>
              <Input placeholder="e.g. BATCH-2026-04" />
            </Form.Item>
            <Form.Item name="reagents" label={t('experiments.fieldReagents')}>
              <Input placeholder={t('experiments.fieldReagentsPlaceholder')} />
            </Form.Item>
            <Form.Item name="equipment" label={t('experiments.fieldEquipment')}>
              <Input placeholder={t('experiments.fieldEquipmentPlaceholder')} />
            </Form.Item>
          </div>
        )}

        <Divider titlePlacement="start" style={{ margin: '8px 0 12px' }}>
          {t('experiments.observationsSection')}
        </Divider>

        <div style={{ marginBottom: 12 }}>
          <Segmented
            size="small"
            value={inputMode}
            onChange={(val) => setInputMode(val as 'form' | 'csv')}
            options={[
              { value: 'form', label: t('experiments.inputModeForm') },
              { value: 'csv', label: t('experiments.inputModeCsv') },
            ]}
          />
        </div>

        {inputMode === 'form' ? (
          <Form.List name="metrics">
            {(fields, { add, remove }) => (
              <Space direction="vertical" style={{ width: '100%' }} size={8}>
                {fields.map(({ key, name, ...restField }) => (
                  <div
                    key={key}
                    style={{
                      display: 'grid',
                      gridTemplateColumns: '1.2fr 0.9fr 1fr 0.8fr 0.7fr 0.8fr 28px',
                      gap: 6,
                      alignItems: 'center',
                    }}
                  >
                    <Form.Item {...restField} name={[name, 'metric_name']} style={{ marginBottom: 0 }}>
                      <Input placeholder={t('experiments.colMetric')} size="small" />
                    </Form.Item>
                    <Form.Item {...restField} name={[name, 'sample_id']} style={{ marginBottom: 0 }}>
                      <Input placeholder={t('experiments.colSample')} size="small" />
                    </Form.Item>
                    <Form.Item {...restField} name={[name, 'condition']} style={{ marginBottom: 0 }}>
                      <Input placeholder={t('experiments.colCondition')} size="small" />
                    </Form.Item>
                    <Form.Item {...restField} name={[name, 'value']} style={{ marginBottom: 0 }}>
                      <Input placeholder={t('experiments.colValue')} size="small" />
                    </Form.Item>
                    <Form.Item {...restField} name={[name, 'unit']} style={{ marginBottom: 0 }}>
                      <Input placeholder={t('experiments.colUnit')} size="small" />
                    </Form.Item>
                    <Form.Item {...restField} name={[name, 'split']} style={{ marginBottom: 0 }}>
                      <Select
                        size="small"
                        allowClear
                        placeholder={t('experiments.colSplit')}
                        options={[
                          { value: 'train', label: 'train' },
                          { value: 'val', label: 'val' },
                          { value: 'test', label: 'test' },
                        ]}
                      />
                    </Form.Item>
                    <Button
                      type="text"
                      size="small"
                      danger
                      icon={<MinusCircleOutlined />}
                      onClick={() => remove(name)}
                    />
                  </div>
                ))}
                <Button
                  type="dashed"
                  size="small"
                  icon={<PlusOutlined />}
                  onClick={() => add({ metric_name: '', value: '' })}
                >
                  {t('experiments.addMetricRowBtn')}
                </Button>
              </Space>
            )}
          </Form.List>
        ) : (
          <Form.Item
            name="csv_content"
            extra={t('experiments.csvHint')}
          >
            <Input.TextArea
              rows={5}
              style={{ fontFamily: 'monospace' }}
              placeholder="sample_id,condition,metric_name,value,unit,notes&#10;R1-CAND-01,Standard,AUC,0.892,ratio,Primary run&#10;CTRL-BL-01,Baseline,AUC,0.814,ratio,Control"
            />
          </Form.Item>
        )}

        <Form.Item name="notes" label={t('experiments.fieldNotes')} style={{ marginTop: 12 }}>
          <Input.TextArea rows={2} placeholder={t('experiments.fieldNotesPlaceholder')} />
        </Form.Item>

        {(status === 'failed' || track === 'computational') && (
          <Form.Item name="failure_log" label={t('experiments.fieldFailureLog')}>
            <Input.TextArea
              rows={3}
              style={{ fontFamily: 'monospace' }}
              placeholder={t('experiments.fieldFailureLogPlaceholder')}
            />
          </Form.Item>
        )}
      </Form>
    </Modal>
  );
}
