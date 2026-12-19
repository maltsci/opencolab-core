import { ArrowLeftOutlined, RobotOutlined, SettingOutlined } from '@ant-design/icons';
import { Badge, Button, Drawer, Result, Space, Spin, Tabs, Tag } from 'antd';
import { useCallback, useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useNavigate, useParams, useSearchParams } from 'react-router-dom';

import PageContainer from '../components/library/PageContainer';
import ProjectActivityTab from '../components/project/ProjectActivityTab';
import ProjectConfigPanel from '../components/project/ProjectConfigPanel';
import ProjectExperimentsTab from '../components/project/experiments/ProjectExperimentsTab';
import ProjectPlansTab from '../components/project/ProjectPlansTab';
import ProjectSuperagentTab from '../components/project/ProjectSuperagentTab';
import ProjectTasksTab from '../components/project/ProjectTasksTab';
import ProjectAssets from './ProjectAssets';
import { ROLES_PRIVILEGED } from '../constants/roles';
import { useAuth } from '../hooks/useAuth';
import apiClient from '../services/api-client';
import type { Project, ProjectTodosResponse } from '../types/project';

const VALID_TABS = ['overview', 'experiments', 'plans', 'tasks', 'activity', 'assets'];

export default function ProjectHome() {
  const { t } = useTranslation();
  const { user } = useAuth();
  const navigate = useNavigate();
  const { projectId } = useParams();
  const [searchParams, setSearchParams] = useSearchParams();
  const [project, setProject] = useState<Project | null>(null);
  const [loading, setLoading] = useState(true);
  const [notFound, setNotFound] = useState(false);
  const [todosCount, setTodosCount] = useState(0);
  const [activityRefreshKey, setActivityRefreshKey] = useState(0);
  const [settingsOpen, setSettingsOpen] = useState(false);

  const tabParam = searchParams.get('tab');
  const activeTab = tabParam && VALID_TABS.includes(tabParam) ? tabParam : 'overview';
  const ticketParam = searchParams.get('ticket');
  const stageParam = searchParams.get('stage');

  const fetchTodosCount = useCallback(() => {
    if (!projectId) return;
    apiClient
      .get<ProjectTodosResponse>(`/projects/${projectId}/superagent/todos`)
      .then((r) => setTodosCount(r.data.total_count ?? 0))
      .catch(() => undefined);
  }, [projectId]);

  const handleWorkspaceChanged = useCallback(() => {
    fetchTodosCount();
    setActivityRefreshKey((k) => k + 1);
  }, [fetchTodosCount]);

  const fetchProject = useCallback(() => {
    if (!projectId) return;
    setLoading(true);
    apiClient
      .get<Project>(`/projects/${projectId}`)
      .then((r) => setProject(r.data))
      .catch((err: unknown) => {
        if ((err as { response?: { status?: number } })?.response?.status === 404) {
          setNotFound(true);
        }
      })
      .finally(() => setLoading(false));
  }, [projectId]);

  useEffect(fetchProject, [fetchProject]);
  useEffect(fetchTodosCount, [fetchTodosCount]);

  if (notFound) {
    return (
      <Result
        status="404"
        title={t('projectHome.notFound')}
        extra={(
          <Button type="primary" onClick={() => navigate('/')}>
            {t('common.back')}
          </Button>
        )}
      />
    );
  }

  if (loading || !project) {
    return (
      <div style={{ display: 'flex', justifyContent: 'center', paddingTop: 120 }}>
        <Spin size="large" />
      </div>
    );
  }

  const isPrivileged = !!user && ROLES_PRIVILEGED.includes(user.role);
  const canManage = isPrivileged || project.is_owner;

  return (
    <PageContainer
      title={project.name}
      titleExtra={project.archived ? <Tag style={{ marginLeft: 8 }}>{t('project.archived')}</Tag> : null}
      description={project.description || undefined}
      extra={(
        <Space wrap>
          <Button
            icon={<RobotOutlined />}
            onClick={() => navigate(`/assistant?project=${encodeURIComponent(project.id)}`)}
          >
            {t('projectHome.openAssistant')}
          </Button>
          <Button
            icon={<SettingOutlined />}
            onClick={() => setSettingsOpen(true)}
          >
            <Space size={6}>
              <span>{t('projectHome.openSettings')}</span>
              <Badge
                count={project.member_count}
                size="small"
                style={{ backgroundColor: '#f0f0f0', color: 'rgba(0, 0, 0, 0.65)', boxShadow: 'none' }}
              />
            </Space>
          </Button>
          <Button icon={<ArrowLeftOutlined />} onClick={() => navigate('/')}>
            {t('projectHome.backToProjects')}
          </Button>
        </Space>
      )}
    >
      <Tabs
        activeKey={activeTab}
        onChange={(key) => setSearchParams({ tab: key }, { replace: true })}
        items={[
          {
            key: 'overview',
            label: t('projectHome.tabSuperagentOverview'),
            children: (
              <ProjectSuperagentTab
                project={project}
                canManage={canManage}
                initialTicketId={ticketParam}
                initialStage={stageParam}
                onClearDeepLink={() =>
                  setSearchParams({ tab: 'overview' }, { replace: true })
                }
                onWorkspaceChanged={handleWorkspaceChanged}
              />
            ),
          },
          {
            key: 'experiments',
            label: t('projectHome.tabExperiments'),
            children: (
              <ProjectExperimentsTab
                project={project}
                canManage={canManage}
                onChanged={handleWorkspaceChanged}
              />
            ),
          },
          {
            key: 'plans',
            label: (
              <Space size={6}>
                <span>{t('projectHome.tabPlans')}</span>
                {todosCount > 0 && <Badge count={todosCount} size="small" />}
              </Space>
            ),
            children: (
              <ProjectPlansTab
                project={project}
                canManage={canManage}
                onOpenTicket={(ticketId) =>
                  setSearchParams(
                    { tab: 'overview', ticket: ticketId },
                    { replace: true },
                  )
                }
                onOpenStage={(stage) =>
                  setSearchParams(
                    { tab: 'overview', stage },
                    { replace: true },
                  )
                }
                onTodosChanged={handleWorkspaceChanged}
              />
            ),
          },
          {
            key: 'tasks',
            label: t('projectHome.tabSessions'),
            children: (
              <ProjectTasksTab
                project={project}
                onOpenTicket={(ticketId) =>
                  setSearchParams(
                    { tab: 'overview', ticket: ticketId },
                    { replace: true },
                  )
                }
                onPrecipitated={handleWorkspaceChanged}
              />
            ),
          },
          {
            key: 'activity',
            label: t('projectHome.tabActivity'),
            children: (
              <ProjectActivityTab
                project={project}
                refreshKey={activityRefreshKey}
                onSelectTicket={(ticketId) =>
                  setSearchParams(
                    { tab: 'overview', ticket: ticketId },
                    { replace: true },
                  )
                }
              />
            ),
          },
          {
            key: 'assets',
            label: t('projectHome.tabAssets'),
            children: <ProjectAssets embedded />,
          },
        ]}
      />
      <Drawer
        title={t('projectHome.settingsDrawerTitle')}
        placement="right"
        size={480}
        open={settingsOpen}
        onClose={() => setSettingsOpen(false)}
        destroyOnHidden={false}
      >
        <ProjectConfigPanel
          project={project}
          canManage={canManage}
          onProjectUpdated={setProject}
        />
      </Drawer>
    </PageContainer>
  );
}
