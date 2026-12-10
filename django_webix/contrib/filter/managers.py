from django.db.models import Q
from django_dal.managers import DALManager, DALQuerySet
from django_dal.params import cxpr


class WebixFilterQueryset(DALQuerySet):
    def delete(self) -> tuple[int, dict[str, int]]:
        self.query.distinct = False
        return super().delete()


class WebixFilterManager(DALManager.from_queryset(WebixFilterQueryset)):
    def get_filter(self, relations_limit: int | None = None) -> Q:
        """
        Who sees a filter, by its visibility:

        - Public: all
        - Private: all only if there is no owner;
          users in the same groups as the owner if shared_edit_group
        - Restricted: owner;
          all only if there is no owner;
          users in selected groups;
          users in the same groups as the owner if
        """
        if cxpr.user is None:
            return Q(
                Q(visibility="public")
                | (Q(visibility="private") & Q(insert_user__isnull=True))
                | (Q(visibility="restricted") & Q(insert_user__isnull=True))
            )
        user_groups = cxpr.user.groups.all()
        return Q(
            Q(visibility="public")
            | (
                Q(visibility="private")
                & (
                    Q(insert_user=cxpr.user)
                    | Q(insert_user__isnull=True)
                    | (Q(shared_edit_group=True) & Q(insert_user__groups__in=user_groups))
                )
            )
            | (
                Q(visibility="restricted")
                & (
                    Q(insert_user=cxpr.user)
                    | Q(insert_user__isnull=True)
                    | Q(assignees_groups__in=user_groups)
                    | (Q(shared_edit_group=True) & Q(insert_user__groups__in=user_groups))
                )
            )
        )

    def get_queryset(self, ignore_filters: bool = False) -> WebixFilterQueryset:
        return super().get_queryset(ignore_filters).distinct()
