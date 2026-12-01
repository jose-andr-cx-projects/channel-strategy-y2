# Bitbucket migration and publishing handover

Status: staged; organisational validation and approval outstanding.

Reuse the SharePoint Refresh manual validation and publishing pattern. Bitbucket is the intended maintained project source after approved transfer. Confluence presents four executive views; Jira retains delivery authority.

## Transfer checklist

1. Compare the staging branch with the latest approved Bitbucket branch. Reconcile differences without force-pushing or overwriting organisational evidence.
2. Review the transfer for controlled content, credentials and unofficial references. Preserve project history and existing deliverable pages.
3. Configure secured repository variables ATLASSIAN_SITE, ATLASSIAN_EMAIL, ATLASSIAN_API_TOKEN, CONFLUENCE_SPACE_KEY, CONFLUENCE_SPACE_ID and CONFLUENCE_TARGETS_JSON.
4. Set CONFLUENCE_TARGETS_JSON to an object with keys project_management, discovery, experience and playbacks. Each value must contain verified id, title and parent_id. Historical Project Management ID 1339392001 is a lead only; verify all four in the live workspace. No page creation or renaming is authorised by this migration.
5. Run validate-confluence-targets. Confirm source coverage, page identities, parent and space; review the existing page bodies and proposed replacement content separately.
6. Only after explicit approval, set CONFLUENCE_TARGETS_APPROVED=true for the controlled publish run and run publish-to-existing-confluence-pages. Remove the approval variable afterwards. The script replaces full page bodies, checks versions and stops on mismatch; writes are sequential, not transactional.
7. Verify all four published bodies and source commit references. Reconcile Jira separately. Record the approved source commit, Bitbucket commit, pipeline result and any partial failure. Do not claim sync or publication until verified.

## Source mapping

| Key | Source |
|---|---|
| project_management | project-overview.md |
| discovery | executive/discovery-and-insights.md |
| experience | executive/experience-concepts-and-validation.md |
| playbacks | executive/stakeholder-playbacks.md |

No automated mirroring or automatic publishing. Keep the four delivery workstreams and detailed evidence intact.