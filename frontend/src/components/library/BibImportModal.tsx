import { Form, Input, Modal, Radio, message } from 'antd';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';

import apiClient from '../../services/api-client';

interface BibImportModalProps {
  projectId: string;
  open: boolean;
  onCancel: () => void;
  onImported: () => void;
}

export default function BibImportModal({
  projectId,
  open,
  onCancel,
  onImported,
}: BibImportModalProps) {
  const { t } = useTranslation();
  const [form] = Form.useForm<{ format: 'auto' | 'bibtex' | 'ris'; content: string }>();
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (values: { format: 'auto' | 'bibtex' | 'ris'; content: string }) => {
    setSubmitting(true);
    try {
      const { data } = await apiClient.post<{ imported_count: number; detected_format: string }>(
        `/projects/${projectId}/library/import-bibliography`,
        values,
      );
      message.success(
        t('bibliography.importSuccess', {
          count: data.imported_count,
          format: data.detected_format.toUpperCase(),
        }),
      );
      form.resetFields();
      onImported();
    } catch (err: unknown) {
      const detail = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
      message.error(detail || t('bibliography.importFailed'));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Modal
      title={t('bibliography.importModalTitle')}
      open={open}
      onCancel={onCancel}
      onOk={() => form.submit()}
      confirmLoading={submitting}
      width={680}
      destroyOnHidden
    >
      <Form
        form={form}
        layout="vertical"
        initialValues={{ format: 'auto', content: '' }}
        onFinish={handleSubmit}
      >
        <Form.Item name="format" label={t('bibliography.formatLabel')}>
          <Radio.Group
            optionType="button"
            buttonStyle="solid"
            options={[
              { value: 'auto', label: t('bibliography.formatAuto') },
              { value: 'bibtex', label: 'BibTeX' },
              { value: 'ris', label: 'RIS' },
            ]}
          />
        </Form.Item>
        <Form.Item
          name="content"
          label={t('bibliography.contentLabel')}
          extra={t('bibliography.contentHint')}
          rules={[{ required: true }]}
        >
          <Input.TextArea
            rows={10}
            style={{ fontFamily: 'monospace' }}
            placeholder={'@article{smith2025,\n  title = {Equivariant Molecular Attention},\n  author = {Alice Smith and Bob Lee},\n  year = {2025},\n  journal = {NeurIPS},\n  doi = {10.1234/example}\n}'}
          />
        </Form.Item>
      </Form>
    </Modal>
  );
}
