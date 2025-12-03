from enum import Enum


class ContentGroupIds(Enum):
    """HubSpot Blog Content Group IDs and Names"""

    GROUP_1 = {"group_id": "160379353119", "group_name": "HR백서_오피니언@H.LAB"}
    GROUP_2 = {"group_id": "160379353127", "group_name": "HR백서_채용가이드@H.LAB"}
    GROUP_3 = {"group_id": "160379353123", "group_name": "HR백서_트렌드리포트@H.LAB"}
    GROUP_4 = {"group_id": "167868419078", "group_name": "고객사례@H.LAB"}
    GROUP_5 = {"group_id": "180989782708", "group_name": "Tool@contents.h.place"}
    GROUP_6 = {"group_id": "180752188082", "group_name": "GroupToolkit@contents.h.place"}
    GROUP_7 = {"group_id": "180751436815", "group_name": "Tools@contents.h.place"}
    GROUP_8 = {"group_id": "176752925717", "group_name": "백서_HOME@contents.h.place"}
    GROUP_9 = {"group_id": "176876643346", "group_name": "백서_라이브러리@contents.h.place"}
    GROUP_10 = {"group_id": "176876643338", "group_name": "백서_오피니언@contents.h.place"}
    GROUP_11 = {"group_id": "176875543041", "group_name": "백서_트렌드@contents.h.place"}
    GROUP_12 = {"group_id": "87695870340", "group_name": "세미나@H.LAB"}
    GROUP_13 = {"group_id": "83948008245", "group_name": "역량센터_연구노트@H.LAB"}
    GROUP_14 = {"group_id": "83948008247", "group_name": "역량센터_채용토픽@H.LAB"}
    GROUP_15 = {"group_id": "83748207936", "group_name": "콘텐츠_솔루션@H.LAB"}
    GROUP_16 = {"group_id": "83422473398", "group_name": "콘텐츠_아티클@H.LAB"}
    GROUP_17 = {"group_id": "83419834418", "group_name": "콘텐츠_인사이트@H.LAB"}
    GROUP_18 = {"group_id": "83422473492", "group_name": "콘텐츠_인터뷰@H.LAB"}
    GROUP_19 = {"group_id": "132777289828", "group_name": "온에어"}

    @classmethod
    def get_all_group_ids(cls) -> str:
        """Returns comma-separated list of all group IDs for API query"""
        return ','.join([group.value["group_id"] for group in cls])

    @classmethod
    def get_group_name(cls, group_id: str) -> str:
        """Get group name by group ID"""
        for group in cls:
            if group.value["group_id"] == group_id:
                return group.value["group_name"]
        return None
