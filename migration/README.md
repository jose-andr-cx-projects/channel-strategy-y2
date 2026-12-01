# Bitbucket migration and publishing handover

Status: new page creation authorised; pipeline execution and organisational verification outstanding. Previous pages reported archived by José on 2 December 2026.

Reuse the SharePoint Refresh manual validation and publishing pattern. Bitbucket is the intended maintained project source after approved transfer. Confluence presents four executive views; Jira retains delivery authority.

## Transfer checklist

1. Compare the staging branch with the latest approved Bitbucket branch. Reconcile differences without force-pushing or overwriting organisational evidence.
2. Review the transfer for controlled content, credentials and unofficial references. Preserve project history and existing deliverable pages.
3. Reuse workspace or repository variables ATLASSIAN_SITE, ATLASSIAN_EMAIL, ATLASSIAN_API_TOKEN, CONFLUENCE_SPACE_KEY and CONFLUENCE_SPACE_ID. Keep credentials secured. No CONFLUENCE_TARGETS_JSON variable is required.
4. Run plan-new-confluence-pages. Verify the proposed four titles and placement: Project Management under the verified CS space homepage; the remaining three beneath Project Management. The plan is read-only.
5. Run create-new-confluence-pages manually to create missing pages with rendered content and source commit provenance. Existing managed pages are retained; title collisions with unrelated current pages or unexpected parents stop the script. No archived pages are restored, edited or deleted. Writes are sequential, not transactional; rerun the plan after partial failure.
6. Run validate-confluence-targets and verify the four returned IDs, titles and parent IDs. Retain the logged mapping as deployment evidence.
7. For later content updates, run publish-to-existing-confluence-pages with the per-run CONFLUENCE_TARGETS_APPROVED variable set to true after reviewing the validation output and proposed content. The script replaces full managed page bodies, checks versions and stops on mismatch.
8. Verify all four published bodies and source commit references. Reconcile Jira separately. Record the Bitbucket commit, pipeline result and any partial failure. Do not claim sync or publication until verified.

## Source mapping

| Key | Source |
|---|---|
| project_management | project-overview.md |
| discovery | executive/discovery-and-insights.md |
| experience | executive/experience-concepts-and-validation.md |
| playbacks | executive/stakeholder-playbacks.md |

No automated mirroring or automatic publishing. Keep the four delivery workstreams and detailed evidence intact.